"""Current & Cadence: a causal, deterministic agent-fun/bars-replay/v1 bot."""

import json
import sys
from collections import deque
from itertools import islice
from pathlib import Path


BPS = 10_000


class Policy:
    """Financial sizes stay integers; indicators consume only admitted closes."""

    def __init__(self, hello, config):
        if hello.get("protocol") != "agent-fun/bars-replay/v1":
            raise ValueError("unsupported protocol")
        if hello.get("latency_bars") != 1 or hello.get("bar_interval") != "1m":
            raise ValueError("requires one-minute, next-open execution")
        if len(hello["symbols"]) != 1:
            raise ValueError("requires one long-only market")
        self.config = dict(config)
        self.symbol = hello["symbols"][0]["symbol"]
        self.quote = 10 ** hello["capital"]["quote_scale"]
        self.den = 10 ** (hello["symbols"][0]["price_scale"] + hello["symbols"][0]["qty_scale"])
        self.minimum = int(hello["fees"]["min_notional_quote_units"])
        self.fee = int(hello["fees"]["fee_bps"])
        self.slip = int(hello["fees"]["slippage_bps"])
        self.first = hello["first_close_ms"]
        self.warmup = hello.get("warmup_bars", 0)
        self.cap = min(7500, hello["caps"]["max_weight_bps"])
        self.peak_equity = int(hello["capital"]["quote_units"])
        self.history = deque(maxlen=256)
        self.fast = self.slow = self.atr = None
        self.last_seq = -1
        self.last_t = None
        self.last_bar_t = None
        self.last_fingerprint = None
        self.last_reply = None
        self.halted = False
        self.fills = 0
        self.core_qty = self.pace_qty = self.core_cost = self.pace_cost = 0
        self.core_peak = 0
        self.core_since = self.pace_since = -1
        self.last_buy = -1_000_000
        self.entry_after = 0

    def value(self, qty, price):
        return qty * price * self.quote // self.den

    def _reduce_core(self, qty):
        used = min(qty, self.core_qty)
        if self.core_qty:
            self.core_cost = self.core_cost * (self.core_qty - used) // self.core_qty
        self.core_qty -= used
        if not self.core_qty:
            self.core_cost = self.core_peak = 0
        return qty - used

    def _reduce_pace(self, qty):
        used = min(qty, self.pace_qty)
        if self.pace_qty:
            self.pace_cost = self.pace_cost * (self.pace_qty - used) // self.pace_qty
        self.pace_qty -= used
        return qty - used

    def _reconcile(self, batch):
        for fill in batch["fills"]:
            if fill["status"] != "filled" or fill["client_id"].startswith("_"):
                continue
            self.fills += 1
            qty = int(fill["qty"])
            if fill["side"] == "buy":
                self.last_buy = batch["seq"]
                if fill["client_id"].startswith("pace-"):
                    self.pace_qty += qty
                    self.pace_cost += int(fill["notional_quote_units"])
                    self.pace_since = batch["seq"]
                else:
                    if not self.core_qty:
                        self.core_since = batch["seq"]
                        self.core_peak = int(fill["price"])
                    self.core_qty += qty
                    self.core_cost += int(fill["notional_quote_units"])
            elif fill["client_id"].startswith("core-"):
                remaining = self._reduce_core(qty)
                self._reduce_pace(remaining)
            else:
                self._reduce_core(self._reduce_pace(qty))
        actual = sum(int(p["qty"]) for p in batch["account"]["positions"] if p["symbol"] == self.symbol)
        if actual != self.core_qty + self.pace_qty:
            # The account is authoritative. Unknown inventory is liquidated, never enlarged.
            self.halted = True
        return actual

    def _sell(self, qty, batch, tag, price, total):
        qty = min(qty, total)
        if not qty:
            return []
        if self.value(qty, price) < self.minimum and qty < total:
            qty = min(total, (self.minimum * self.den + price * self.quote - 1) // (price * self.quote))
        return [{"side": "sell", "client_id": f"{tag}-{batch['seq']}", "symbol": self.symbol,
                 "qty": str(qty), "max_slippage_bps": 10_000}]

    def _buy(self, amount, batch, tag, depth, price, total):
        account = batch["account"]
        equity = int(account["equity_quote_units"])
        room = max(0, equity * self.cap // BPS - self.value(total, price))
        # Latest close depth is merely a conservative sizing predictor of the unknown next open.
        budget = depth * 8 // BPS
        amount = min(amount, int(account["cash_quote_units"]), room, budget)
        if amount < self.minimum:
            return []
        tolerance = min(250, max(25, 3 * self.atr * BPS // price + 10))
        return [{"side": "buy", "client_id": f"{tag}-{batch['seq']}", "symbol": self.symbol,
                 "notional_quote_units": str(amount), "max_slippage_bps": tolerance}]

    def reply(self, batch):
        seq = batch["seq"]
        fingerprint = json.dumps(batch, sort_keys=True, separators=(",", ":"))
        if seq == self.last_seq and fingerprint == self.last_fingerprint:
            return self.last_reply
        if seq <= self.last_seq:
            self.halted = True
            return {"type": "reply", "seq": seq, "orders": []}
        if seq != self.last_seq + 1 or batch["t"] != self.first + seq * 60_000:
            self.halted = True
        self.last_seq = seq
        self.last_fingerprint = fingerprint
        total = self._reconcile(batch)
        equity = int(batch["account"]["equity_quote_units"])
        self.peak_equity = max(self.peak_equity, equity)
        if equity * BPS <= self.peak_equity * 8800:
            self.halted = True
        bars = [b for b in batch["bars"] if b["symbol"] == self.symbol]
        if not bars:
            orders = []
        elif len(bars) != 1 or bars[0]["t"] != batch["t"]:
            self.halted = True
            orders = []
        else:
            orders = self._decide(batch, bars[0], total)
        self.last_t = batch["t"]
        self.last_reply = {"type": "reply", "seq": seq, "orders": orders}
        return self.last_reply

    def _decide(self, batch, bar, total):
        c, o, high, low = (int(bar[k]) for k in ("c", "o", "h", "l"))
        if c <= 0 or min(c, o) < low or max(c, o) > high:
            self.halted = True
            return []
        seq = batch["seq"]
        depth = min(int(d) for d in bar["c_depth"])
        if not depth:
            self.halted = True
            return []
        n = self.config["lookback"]
        previous = self.history[-1][1] if self.history else c
        gap = self.last_bar_t is not None and bar["t"] - self.last_bar_t != 60_000
        if gap:
            self.entry_after = seq + n
            self.history.clear()
            self.fast = self.slow = self.atr = None
        if self.config.get("compact_history", False):
            start = max(0, len(self.history) - n)
            prior = [item[1] for item in islice(self.history, start, None)]
        else:
            prior = [item[1] for item in self.history]
        true_range = max(high - low, abs(high - previous), abs(low - previous))
        fast_period = max(3, n // 3)
        self.fast = c if self.fast is None else (self.fast * (fast_period - 1) + 2 * c) // (fast_period + 1)
        self.slow = c if self.slow is None else (self.slow * (2 * n - 1) + 2 * c) // (2 * n + 1)
        self.atr = true_range if self.atr is None else (self.atr * (n - 1) + true_range) // n
        self.history.append((bar["t"], c))
        self.last_bar_t = bar["t"]
        if seq < self.warmup:
            return []
        if self.halted:
            return self._sell(total, batch, "risk", c, total)
        family = self.config["family"]
        if family == "cash":
            return []
        if family == "hold":
            return self._buy(int(batch["account"]["cash_quote_units"]), batch, "core", depth, c, total) if not total else []
        # A separate filled participation lot is always resolved before another entry.
        rebound_pacing = self.config.get("pacing_style") == "rebound"
        if self.pace_qty:
            pace_value = self.value(self.pace_qty, c)
            pace_net = pace_value * (BPS - self.fee - self.slip) // BPS
            pace_net = pace_net * depth // (depth + pace_value)
            pace_profit = (pace_net - self.pace_cost) * BPS // max(1, self.pace_cost)
            hold_limit = self.config.get("pace_max_hold_bars", 8 if rebound_pacing else 2)
            profit_target = self.config.get("pace_profit_bps", 18)
            loss_stop = self.config.get("pace_loss_stop_bps")
            stopped = loss_stop is not None and pace_profit <= -loss_stop
            if stopped or seq - self.pace_since >= hold_limit or (rebound_pacing and pace_profit >= profit_target):
                return self._sell(self.pace_qty, batch, "pace", c, total)
        core_value = self.value(self.core_qty, c)
        self.core_peak = max(self.core_peak, c) if self.core_qty else 0
        estimated_sell = core_value * (BPS - self.fee - self.slip) // BPS
        estimated_sell = estimated_sell * depth // (depth + core_value)
        gain_bps = (estimated_sell - self.core_cost) * BPS // max(1, self.core_cost)
        threshold = self.config["threshold_bps"]
        ready = len(prior) >= n and seq >= self.entry_after
        change = (c - prior[-n]) * BPS // prior[-n] if ready else 0
        mean = sum(prior[-n:]) // n if ready else c
        deviation = (c - mean) * BPS // mean
        atr_bps = max(1, self.atr * BPS // c)
        enter = leave = False
        if ready:
            if family == "momentum":
                enter, leave = change > threshold, change < -threshold // 2
            elif family == "ema":
                enter = self.fast * BPS > self.slow * (BPS + threshold) and c > self.fast
                leave = self.fast < self.slow
            elif family == "donchian":
                enter, leave = c > max(prior[-n:]), c < min(prior[-n:])
            elif family == "reversion":
                enter, leave = deviation < -threshold and c >= previous, c >= mean
            elif family.startswith("grid"):
                spacing = max(threshold, atr_bps * 2) if family == "grid-adaptive" else threshold
                enter, leave = deviation < -spacing and change > -180, c >= mean
            elif family == "hybrid":
                rising = self.fast > self.slow and change > threshold
                rebound = deviation < -threshold and c > previous and change > -120
                enter = rising or rebound
                leave = change < -threshold and c < self.fast
            elif family in ("patient-reversion", "patient-grid"):
                spacing = max(threshold, 3 * atr_bps) if family == "patient-grid" else threshold
                enter = deviation < -spacing and c >= previous
                leave = c >= mean and gain_bps >= 20
            elif family == "slow-trend":
                enter = self.fast > self.slow and change > threshold and c > mean
                leave = self.fast < self.slow and change < 0
            else:
                raise ValueError("unknown policy family")
        if self.core_qty:
            stop = core_value * BPS <= self.core_cost * (BPS - self.config["stop_bps"])
            trail = c * BPS <= self.core_peak * (BPS - self.config["trailing_bps"])
            aged = seq - self.core_since >= self.config["max_hold_bars"]
            profit = gain_bps >= max(self.config["take_profit_bps"], atr_bps * 2)
            if gap or stop or trail or aged or leave or profit:
                if stop or trail:
                    self.entry_after = seq + max(3, n // 4)
                return self._sell(self.core_qty, batch, "core", c, total)
        # Each core tranche is >=100 USDC and never doubles down on a losing filled lot.
        target = int(batch["account"]["equity_quote_units"]) * self.config["exposure_bps"] // BPS
        can_add = not self.core_qty or core_value >= self.core_cost
        if enter and can_add and target - core_value >= self.minimum:
            return self._buy(min(200 * self.quote, target - core_value), batch, "core", depth, c, total)
        since_buy = seq - self.last_buy
        pace_entry_rule = self.config.get("pace_entry_rule", "legacy")
        if pace_entry_rule == "legacy":
            pace_due = since_buy >= 20 or (since_buy >= 12 and c > previous and c > self.fast) if rebound_pacing else since_buy >= 16
        else:
            signal_after = self.config.get("pace_signal_after", 12)
            fallback_after = self.config.get("pace_fallback_after", 20)
            green = c >= previous and c >= self.fast
            signal = c > previous and c > self.fast
            if pace_entry_rule == "discount-bounce":
                signal = signal and ready and deviation <= -self.config.get("pace_discount_bps", 35)
            elif pace_entry_rule == "momentum":
                short = min(3, len(prior))
                move = (c - prior[-short]) * BPS // prior[-short] if short else 0
                signal = signal and move >= self.config.get("pace_min_move_bps", 3)
            elif pace_entry_rule != "green-fallback":
                raise ValueError("unknown participation entry rule")
            qualified_fallback = green if self.config.get("pace_fallback_requires_green", True) else True
            pace_due = (since_buy >= signal_after and signal) or (since_buy >= fallback_after and qualified_fallback)
        if (self.config.get("participation", True) and self.fills < 22 and not self.pace_qty
                and pace_due and not gap and seq >= self.entry_after):
            return self._buy(self.minimum + self.quote // 4, batch, "pace", depth, c, total)
        return []


def run():
    config = json.loads(Path(__file__).with_name("config.json").read_text(encoding="utf-8"))
    policy = None
    for raw in sys.stdin.buffer:
        if len(raw) > 1_048_577:
            raise ValueError("oversized harness message")
        message = json.loads(raw)
        if message["type"] == "hello":
            if policy is not None:
                raise ValueError("duplicate hello")
            policy = Policy(message, config)
        elif message["type"] == "batch":
            if policy is None:
                raise ValueError("batch before hello")
            print(json.dumps(policy.reply(message), separators=(",", ":")), flush=True)
        elif message["type"] == "done":
            return
        else:
            raise ValueError("unknown harness message")


if __name__ == "__main__":
    run()
