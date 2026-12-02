"""Offline only: exact-integer paper replay, chronological selection and evidence."""

import argparse
import copy
import gzip
import hashlib
import itertools
import json
import statistics
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path

from main import BPS, Policy


ROOT = Path(__file__).resolve().parent


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def digest(obj):
    return hashlib.sha256(canonical(obj)).hexdigest()


def save(path, obj):
    Path(path).write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def load_data(kit):
    kit = Path(kit)
    info = json.loads((kit / "kit.json").read_text(encoding="utf-8"))
    manifest = json.loads((kit / "dataset/manifest.json").read_text(encoding="utf-8"))
    for entry in info["files"]:
        data = (kit / entry["path"]).read_bytes()
        if len(data) != entry["size"] or hashlib.sha256(data).hexdigest() != entry["sha256"]:
            raise ValueError("kit integrity failed: " + entry["path"])
    if digest(manifest) != info["dataset_sha256"]:
        raise ValueError("canonical manifest digest mismatch")
    symbol = manifest["symbols"][0]
    raw = gzip.decompress((kit / "dataset" / symbol["file"]).read_bytes())
    if hashlib.sha256(raw).hexdigest() != symbol["ndjson_sha256"]:
        raise ValueError("decompressed dataset digest mismatch")
    bars = [json.loads(line) for line in raw.splitlines()]
    if len(bars) != manifest["window"]["bars"]:
        raise ValueError("unexpected dataset length")
    return bars, manifest, info


def make_hello(bars, manifest=None):
    symbol = manifest["symbols"][0] if manifest else {
        "symbol": "CBBTC", "mint": "cbbtcf3aa214zXHbiAZQwf4122FBYbraNdFqgw4iMij", "price_scale": 5, "qty_scale": 8}
    return {
        "type": "hello", "protocol": "agent-fun/bars-replay/v1", "seed": "1",
        "symbols": [{k: symbol[k] for k in ("symbol", "mint", "price_scale", "qty_scale")}],
        "capital": {"quote": "USDC", "quote_scale": 6, "quote_units": "1000000000"},
        "bar_interval": "1m", "first_close_ms": bars[0]["t"],
        "caps": {"max_open_positions": 1, "max_orders_per_bar": 16, "max_weight_bps": 10000,
                 "shorts": False, "leverage": False},
        "fees": {"fee_bps": 4, "slippage_bps": 2, "min_notional_quote_units": "100000000"},
        "latency_bars": 1,
    }


class Replay:
    """Independently authored financial model; official grade remains authoritative."""

    def __init__(self, hello, fee_multiplier=1):
        self.hello = copy.deepcopy(hello)
        self.symbol = hello["symbols"][0]["symbol"]
        self.quote = 10 ** hello["capital"]["quote_scale"]
        self.den = 10 ** (hello["symbols"][0]["price_scale"] + hello["symbols"][0]["qty_scale"])
        self.cash = self.start = int(hello["capital"]["quote_units"])
        self.qty = self.cost = 0
        self.fee = min(BPS, hello["fees"]["fee_bps"] * fee_multiplier)
        self.slip = hello["fees"]["slippage_bps"]
        self.minimum = int(hello["fees"]["min_notional_quote_units"])
        self.pending = []
        self.used_ids = set()
        self.resolutions = []
        self.equities = [self.cash]
        self.exposures = []
        self.episodes = []
        self.episode = 0
        self.close = None
        self.depth = None
        self.replies = []
        self.accepted = set()
        self.maximum_inventory_bps = 0

    def value(self, qty, price):
        return qty * price * self.quote // self.den

    def account(self):
        return {"cash_quote_units": str(self.cash),
                "positions": [{"symbol": self.symbol, "qty": str(self.qty), "cost_quote_units": str(self.cost)}] if self.qty else [],
                "equity_quote_units": str(self.cash + (self.value(self.qty, self.close) if self.close else 0))}

    def _fill(self, pending, bar, pool, flatten=False):
        order, amount, reference, reason, seq, index = pending
        fill = {"client_id": order["client_id"], "symbol": order["symbol"], "side": order["side"],
                "status": "rejected", "reason": reason, "decided_bar": self.hello["first_close_ms"] + seq * 60_000,
                "fill_bar": self.hello["first_close_ms"] + (seq + 1) * 60_000,
                "price": "0", "qty": "0", "notional_quote_units": "0", "fee_quote_units": "0"}
        if reason is None and bar is None:
            fill["reason"] = "no_bar"
        elif reason is None:
            price = int(bar["c" if flatten else "o"])
            if order["side"] == "buy":
                spend = amount * (BPS - self.fee) // BPS
                factor = pool["y"] * (pool["y"] + spend) / pool["k"]
                paid = price * (BPS + self.slip) * factor.numerator // (BPS * factor.denominator)
                qty = spend * self.den // (paid * self.quote)
                if paid * BPS > reference * (BPS + order["max_slippage_bps"]):
                    fill["reason"] = "max_slippage"
                elif not qty:
                    fill["reason"] = "zero_amount"
                else:
                    self.cash -= amount
                    self.qty += qty
                    self.cost += amount
                    self.episode -= amount
                    pool["y"] += spend
                    fill.update(status="filled", price=str(paid), qty=str(qty),
                                notional_quote_units=str(amount), fee_quote_units=str(amount - spend))
            else:
                value = self.value(amount, price)
                factor = (pool["k"] + value * pool["y"]) / (pool["y"] ** 2)
                paid = max(1, price * (BPS - self.slip) * factor.denominator // (BPS * factor.numerator))
                if not flatten and paid * BPS < reference * (BPS - order["max_slippage_bps"]):
                    fill["reason"] = "max_slippage"
                else:
                    gross = self.value(amount, paid)
                    proceeds = gross * (BPS - self.fee) // BPS
                    self.cash += proceeds
                    self.cost = self.cost * (self.qty - amount) // self.qty
                    self.qty -= amount
                    self.episode += proceeds
                    pool["y"] = pool["k"] * pool["y"] / (pool["k"] + value * pool["y"])
                    fill.update(status="filled", price=str(paid), qty=str(amount),
                                notional_quote_units=str(proceeds), fee_quote_units=str(gross - proceeds))
                    if not self.qty:
                        self.episodes.append(self.episode)
                        self.episode = 0
        if flatten:
            fill["decided_bar"] = fill["fill_bar"] = bar["t"]
        self.resolutions.append(dict(fill, kind="flatten" if flatten else "order", seq=seq, index=index,
                                     cash_after_quote_units=str(self.cash)))
        assert self.cash >= 0 and self.qty >= 0 and self.cost >= 0
        return fill

    @staticmethod
    def pool(depths):
        depth = 1 / sum((Fraction(1, int(d)) for d in depths), Fraction())
        return {"y": depth, "k": depth * depth}

    def batch(self, seq, bar):
        pool = self.pool(bar["o_depth"]) if bar else None
        fills = [self._fill(p, bar, pool) for p in self.pending]
        self.pending = []
        if bar:
            self.close, self.depth = int(bar["c"]), bar["c_depth"]
        account = self.account()
        equity = int(account["equity_quote_units"])
        self.equities.append(equity)
        invested = equity - self.cash
        self.exposures.append(invested / max(1, equity))
        self.maximum_inventory_bps = max(self.maximum_inventory_bps, invested * BPS // max(1, equity))
        wire = {k: bar[k] for k in ("t", "o", "h", "l", "c", "v", "o_depth", "c_depth")} if bar else None
        if wire:
            wire["symbol"] = self.symbol
        return {"type": "batch", "seq": seq, "t": self.hello["first_close_ms"] + seq * 60_000,
                "bars": [wire] if wire else [], "fills": fills, "account": account}

    def submit(self, reply, last=False, clamp=None):
        self.replies.append(copy.deepcopy(reply))
        cash_used = bought = sold = 0
        equity = int(self.account()["equity_quote_units"])
        for index, order in enumerate(reply["orders"]):
            amount = int(order["notional_quote_units"] if order["side"] == "buy" else order["qty"])
            key = (reply["seq"], index)
            reason = None
            if index >= self.hello["caps"]["max_orders_per_bar"]:
                reason = "max_orders_per_bar"
            elif order["client_id"] in self.used_ids:
                reason = "duplicate_client_id"
            elif order["symbol"] != self.symbol:
                reason = "not_in_universe"
            elif amount == 0:
                reason = "zero_amount"
            elif reply["seq"] < self.hello.get("warmup_bars", 0):
                reason = "warmup"
            elif last:
                reason = "after_end"
            elif self.close is None:
                reason = "no_bar"
            elif order["side"] == "buy":
                room = equity * self.hello["caps"]["max_weight_bps"] // BPS - self.value(self.qty, self.close) - bought
                if clamp and key in clamp:
                    amount = max(0, min(amount, self.cash - cash_used, room))
                if amount < self.minimum:
                    reason = "below_min_notional"
                elif amount > self.cash - cash_used:
                    reason = "insufficient_cash"
                elif amount > room:
                    reason = "max_weight"
                else:
                    cash_used += amount
                    bought += amount
            else:
                available = self.qty - sold
                if clamp and key in clamp:
                    amount = min(amount, available)
                if not amount or amount > available:
                    reason = "insufficient_position"
                elif amount != available and self.value(amount, self.close) < self.minimum:
                    reason = "below_min_notional"
                else:
                    sold += amount
            if reason is None:
                self.accepted.add(key)
            self.used_ids.add(order["client_id"])
            self.pending.append((order, amount, self.close, reason, reply["seq"], index))

    def finish(self):
        for pending in self.pending:
            self._fill(pending, None, None)
        self.pending = []
        if self.qty:
            order = {"client_id": "_flatten_0", "symbol": self.symbol, "side": "sell", "max_slippage_bps": BPS}
            bar = {"c": str(self.close), "t": self.hello["first_close_ms"] + (len(self.replies) - 1) * 60_000}
            self._fill((order, self.qty, self.close, None, len(self.replies) - 1, 0), bar, self.pool(self.depth), True)
        self.equities.append(self.cash)
        assert self.qty == 0 and sum(self.episodes) == self.cash - self.start
        peak = self.start
        drawdown = Fraction()
        for equity in self.equities:
            peak = max(peak, equity)
            drawdown = max(drawdown, Fraction(peak - equity, peak))
        filled = [f for f in self.resolutions if f["status"] == "filled"]
        own = [f for f in filled if f["kind"] == "order"]
        fees = sum(int(f["fee_quote_units"]) for f in filled)
        turnover = sum(int(f["notional_quote_units"]) for f in filled)
        return {"net_quote_units": self.cash - self.start, "net_usdc": (self.cash - self.start) / self.quote,
                "final_cash_quote_units": self.cash, "return": (self.cash - self.start) / self.start,
                "max_drawdown": float(drawdown), "max_drawdown_fixed9": drawdown.numerator * 10**9 // drawdown.denominator,
                "own_fills": len(own), "rejected": len(self.resolutions) - len(filled), "fees_usdc": fees / self.quote,
                "turnover_usdc": turnover / self.quote, "mean_exposure": statistics.mean(self.exposures) if self.exposures else 0,
                "max_inventory_bps": self.maximum_inventory_bps, "episodes": len(self.episodes),
                "wins": sum(p > 0 for p in self.episodes), "losses": sum(p < 0 for p in self.episodes),
                "episode_pnls_usdc": [p / self.quote for p in self.episodes],
                "action_sha256": digest(self.replies), "meets_activity_and_dd": len(own) >= 20 and drawdown <= Fraction(1, 4)}


def simulate(bars, config, hello=None, fees=1, fixed=None, clamp=None, driver=None, capture=False):
    hello = copy.deepcopy(hello or make_hello(bars))
    engine = Replay(hello, fees)
    policy = driver or Policy(hello, config)
    end = bars[-1]["t"]
    by_t = {bar["t"]: bar for bar in bars if not bar.get("missing")}
    count = (end - hello["first_close_ms"]) // 60_000 + 1
    for seq in range(count):
        batch = engine.batch(seq, by_t.get(hello["first_close_ms"] + seq * 60_000))
        reply = copy.deepcopy(fixed[seq]) if fixed is not None else policy.reply(batch)
        engine.submit(reply, seq == count - 1, clamp)
    metrics = engine.finish()
    return (metrics, engine) if capture else metrics


def candidates(plan):
    for family in plan["families"]:
        if family in ("cash", "hold"):
            yield dict(family=family, lookback=24, threshold_bps=35, take_profit_bps=60,
                       exposure_bps=6000, max_hold_bars=48, stop_bps=120, trailing_bps=80, participation=False)
            continue
        keys = list(plan["grid"])
        for values in itertools.product(*(plan["grid"][key] for key in keys)):
            yield dict(zip(keys, values), family=family)


def study(kit, out, plan_path=None):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    plan = json.loads(Path(plan_path or ROOT / "research-plan.json").read_text(encoding="utf-8"))
    save(out / "plan.json", plan)
    bars, manifest, info = load_data(kit)
    save(out / "provenance.json", {"retrieved_at": datetime.now(timezone.utc).isoformat(), "manifest": manifest,
                                  "kit_dataset_sha256": info["dataset_sha256"], "source_sha256": digest((ROOT / "main.py").read_text()),
                                  "plan_sha256": digest(plan), "phase": "dev", "race_data_read": False})
    comparisons = []
    for config in candidates(plan):
        train = simulate(bars[:720], config)
        validations = [simulate(bars[a:b], config) for a, b in plan["selection"]["validation"]]
        pnls = [v["net_usdc"] for v in validations]
        score = statistics.mean(pnls) - 0.5 * (max(pnls) - min(pnls)) - 150 * max(v["max_drawdown"] for v in validations)
        preferred = train["net_quote_units"] > 0 and all(v["net_quote_units"] >= 0 for v in validations)
        if plan["version"] >= 3:
            score = train["net_usdc"] + sum(pnls) - 0.5 * (max(pnls) - min(pnls)) - 150 * max([train["max_drawdown"]] + [v["max_drawdown"] for v in validations])
            preferred = train["net_quote_units"] > 0 and train["net_usdc"] + sum(pnls) > 0
        comparisons.append({"config": config, "training": train, "validation": validations, "objective": score,
                            "preferred": preferred})
        if len(comparisons) % 12 == 0:
            print(f"evaluated {len(comparisons)} configurations", flush=True)
    eligible = [c for c in comparisons if c["config"]["family"] not in ("cash", "hold")]
    if plan["version"] >= 3 and any(c["training"]["net_quote_units"] > 0 for c in eligible):
        eligible = [c for c in eligible if c["training"]["net_quote_units"] > 0]
    preferred = [c for c in eligible if c["preferred"]]
    selected = max(preferred or eligible, key=lambda c: (c["objective"], digest(c["config"])))
    save(out / "comparisons.json", comparisons)
    frozen = {"selected_at": datetime.now(timezone.utc).isoformat(), "config": selected["config"],
              "objective": selected["objective"], "preferred_candidate_available": bool(preferred),
              "selection_count": len(comparisons), "config_sha256": digest(selected["config"]),
              "terminal_opened": False}
    save(out / "frozen.json", frozen)
    save(ROOT / "config.json", selected["config"])
    # No selection path reads the following outcomes. This lockbox is internal to one day.
    full, engine = simulate(bars, selected["config"], make_hello(bars, manifest), capture=True)
    terminal = simulate(bars[1153:], selected["config"])
    blocks = [simulate(bars[a:a + 240], selected["config"]) for a in range(0, len(bars) - 239, 240)]
    costs = {"base": full, "fee2x_closed_loop": simulate(bars, selected["config"], fees=2),
             "fee2x_frozen_actions": simulate(bars, selected["config"], fees=2, fixed=engine.replies, clamp=engine.accepted)}
    for name, slip, divisor, fees in [("slippage2x", 4, 1, 1), ("depth_half", 2, 2, 1), ("joint", 4, 2, 2)]:
        changed = copy.deepcopy(bars)
        for bar in changed:
            for key in ("o_depth", "c_depth"):
                bar[key] = [str(max(1, int(d) // divisor)) for d in bar[key]]
        hello = make_hello(changed, manifest)
        hello["fees"]["slippage_bps"] = slip
        costs[name] = simulate(changed, selected["config"], hello, fees=fees)
    ablations = {}
    for name, change in [("no_participation", {"participation": False}), ("no_core", {"exposure_bps": 0}),
                         ("fixed_grid", {"family": "grid-fixed"}), ("adaptive_grid", {"family": "grid-adaptive"})]:
        ablations[name] = simulate(bars, dict(selected["config"], **change))
    walk_forward = []
    for a, b in ((481, 720), (721, 960), (961, 1152)):
        before = []
        for config in (c["config"] for c in eligible):
            metric = simulate(bars[:a - 1], config)
            before.append((metric["net_usdc"] - 150 * metric["max_drawdown"], digest(config), config))
        config = max(before, key=lambda x: x[:2])[2]
        walk_forward.append({"train_end": a - 1, "test": [a, b], "config": config, "metrics": simulate(bars[a:b], config)})
    report = {"frozen": frozen, "full_dev_descriptive": full, "internal_terminal": terminal,
              "aligned_240_bar_blocks": blocks, "costs": costs, "ablations": ablations, "walk_forward": walk_forward,
              "limits": ["One permitted development day; no independent-day OOS or race results.",
                         "Terminal internal holdout is inspected only after selection; no reselection.",
                         "Research simulator must be reconciled against official Docker grade.",
                         "Stops and cadence do not guarantee future fills, drawdown or profit."]}
    save(out / "report.json", report)
    save(out / "actions.json", engine.replies)
    save(out / "resolutions.json", engine.resolutions)
    save(out / "equity.json", engine.equities)
    print(json.dumps({"config": selected["config"], "dev": full, "terminal": terminal, "blocks_fills": [b["own_fills"] for b in blocks]}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--kit", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--plan")
    args = parser.parse_args()
    study(args.kit, args.out, args.plan)
