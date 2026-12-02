"""Local evidence: synthetic risks and independent reconciliation of official actions."""

import argparse
import copy
import hashlib
import json
from pathlib import Path

from research import ROOT, digest, load_data, make_hello, save, simulate


def synthetic(count=240, drift=0, shock=None, depth=1_000_000_000_000):
    bars = []
    price = 10_000_000_000
    for i in range(count):
        previous = price
        price = price * (10000 + drift) // 10000
        if shock and i == shock[0]:
            price = max(100, price * shock[1] // 10000)
        bars.append({"t": 1_800_000_000_000 + i * 60000, "o": str(previous),
                     "h": str(max(previous, price)), "l": str(min(previous, price)), "c": str(price),
                     "v": None, "o_depth": [str(depth)], "c_depth": [str(depth)]})
    return bars


def invested_shock(ratio=10000, collapse_depth=False):
    """Build an adverse reversal after the selected policy has time to acquire core."""
    bars = []
    price = 10_000_000_000
    for i in range(240):
        previous = price
        price = price * (9990 if i < 120 else 10000) // 10000
        if i == 136:
            price = max(100, price * ratio // 10000)
        depth = 100_000_000 if collapse_depth and i >= 136 else 1_000_000_000_000
        bars.append({"t": 1_800_000_000_000 + i * 60000, "o": str(previous), "h": str(max(previous, price)),
                     "l": str(min(previous, price)), "c": str(price), "v": None,
                     "o_depth": [str(depth)], "c_depth": [str(depth)]})
    return bars


def momentum_crash(ratio=5000, collapse_depth=False):
    """Adverse tail test: a synthetic trend carries a core before a sudden close-gap."""
    bars = []
    price = 10_000_000_000
    for i in range(240):
        previous = price
        price = price * 10002 // 10000
        if i == 136:
            price = max(100, price * ratio // 10000)
        depth = 100_000_000 if collapse_depth and i >= 136 else 1_000_000_000_000
        bars.append({"t": 1_800_000_000_000 + i * 60000, "o": str(previous), "h": str(max(previous, price)),
                     "l": str(min(previous, price)), "c": str(price), "v": None,
                     "o_depth": [str(depth)], "c_depth": [str(depth)]})
    return bars


def risk_stress_config(config):
    return dict(config, family="momentum", lookback=12, threshold_bps=15, take_profit_bps=10_000,
                max_hold_bars=240, stop_bps=120, trailing_bps=120, participation=False)


def stress(config):
    scenarios = {
        "flat": synthetic(), "rising": synthetic(drift=3), "falling": synthetic(drift=-3),
        "tail_50pct_while_core_invested": momentum_crash(5000),
        "tail_99pct_while_core_invested": momentum_crash(100),
        "shallow_pool": synthetic(depth=10_000_000_000),
    }
    alternating = synthetic()
    for i, bar in enumerate(alternating):
        price = 10_000_000_000 + (20_000_000 if i % 2 else -20_000_000)
        for key in ("o", "h", "l", "c"):
            bar[key] = str(price)
    scenarios["alternating_whipsaw"] = alternating
    gaps = synthetic(drift=3)
    for index in (1, 17, 65, 122):
        gaps[index]["missing"] = True
    scenarios["four_missing_minutes"] = gaps
    scenarios["depth_collapse_while_invested"] = momentum_crash(10_000, collapse_depth=True)
    reports = {}
    for name, bars in scenarios.items():
        stress_config = risk_stress_config(config) if "while_core_invested" in name or "collapse_while_invested" in name else config
        metrics, engine = simulate(bars, stress_config, capture=True)
        own = [f for f in engine.resolutions if f["status"] == "filled" and f["kind"] == "order"]
        core_buys_before_shock = [f for f in own if f["side"] == "buy" and f["client_id"].startswith("core-") and f["fill_bar"] < bars[136]["t"]]
        observed_pre_shock_exposure = engine.exposures[135]
        if "while_core_invested" in name or "collapse_while_invested" in name:
            assert core_buys_before_shock and observed_pre_shock_exposure > 0.55, "risk test never acquired substantial core"
        reports[name] = {"metrics": metrics, "core_fills_before_index136": len(core_buys_before_shock),
                         "exposure_before_index136": observed_pre_shock_exposure,
                         "engineering": {"no_negative_cash": all(e >= 0 for e in engine.equities),
                                         "ends_flat": engine.qty == 0, "orders_lte_16": all(len(r["orders"]) <= 16 for r in engine.replies),
                                         "buy_minimum": all(int(f["notional_quote_units"]) >= 100_000_000 for f in own if f["side"] == "buy")}}
    return reports


def official_reconcile(kit, official, config):
    bars, manifest, info = load_data(kit)
    official = Path(official)
    action_path = official / "action-log.json"
    log = json.loads(action_path.read_text(encoding="utf-8"))
    hello = log["hello"]
    base, engine = simulate(bars, config, hello, capture=True)
    exact_actions = engine.replies == log["replies"]
    if not exact_actions:
        first = next(i for i, (a, b) in enumerate(zip(engine.replies, log["replies"])) if a != b)
        raise AssertionError(f"official actions diverge from local replay at {first}")
    fixed, fixed_engine = simulate(bars, config, hello, fixed=log["replies"], capture=True)
    assert base == fixed
    summary = json.loads((official / "summary.json").read_text(encoding="utf-8"))
    score = json.loads((official / "score.json").read_text(encoding="utf-8")) if (official / "score.json").exists() else None
    return {"all_action_replies_identical": exact_actions, "reply_count": len(log["replies"]),
            "official_action_file_sha256": hashlib.sha256(action_path.read_bytes()).hexdigest(),
            "source_sha256": hashlib.sha256((ROOT / "main.py").read_bytes()).hexdigest(),
            "config_sha256": digest(config), "kit_dataset_sha256": info["dataset_sha256"],
            "ndjson_sha256": manifest["dataset_sha256"], "replayed_metrics": base,
            "summary": summary, "score": score,
            "fee2x_frozen_actions": simulate(bars, config, hello, fees=2, fixed=engine.replies, clamp=engine.accepted),
            "fee2x_closed_loop": simulate(bars, config, hello, fees=2),
            "note": "Official numeric metrics must be compared explicitly with replayed_metrics; host result hashes are not claimed equal to server."}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--kit")
    parser.add_argument("--official")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    report = {"source": "main-agent local checks", "synthetic": stress(config)}
    if args.official:
        report["official_reconciliation"] = official_reconcile(args.kit, args.official, config)
    save(args.out, report)
    print(json.dumps({name: {"net_usdc": row["metrics"]["net_usdc"], "max_drawdown": row["metrics"]["max_drawdown"],
                             "fills": row["metrics"]["own_fills"], "engineering_pass": all(row["engineering"].values())}
                      for name, row in report["synthetic"].items()}, indent=2))


if __name__ == "__main__":
    main()
