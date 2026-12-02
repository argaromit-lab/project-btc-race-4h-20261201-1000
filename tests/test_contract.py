import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

from main import Policy
from research import Replay, make_hello, simulate
from validate import momentum_crash, risk_stress_config


ROOT = Path(__file__).resolve().parents[1]
CONFIG = {"family": "hybrid", "lookback": 12, "threshold_bps": 35, "take_profit_bps": 60,
          "exposure_bps": 6000, "max_hold_bars": 48, "stop_bps": 120, "trailing_bps": 80,
          "participation": True}


def tape(count=240, price=10_000_000_000, depth=1_000_000_000_000):
    return [{"t": 1_800_000_000_000 + i * 60_000, "o": str(price), "h": str(price),
             "l": str(price), "c": str(price), "v": None,
             "o_depth": [str(depth)], "c_depth": [str(depth)]} for i in range(count)]


def buy(client="b", amount=100_000_000, tolerance=10000):
    return {"side": "buy", "client_id": client, "symbol": "CBBTC",
            "notional_quote_units": str(amount), "max_slippage_bps": tolerance}


def sell(qty, client="s"):
    return {"side": "sell", "client_id": client, "symbol": "CBBTC", "qty": str(qty), "max_slippage_bps": 10000}


def submit(engine, seq, orders, last=False):
    engine.submit({"type": "reply", "seq": seq, "orders": orders}, last)


class FinancialContract(unittest.TestCase):
    def setUp(self):
        self.bars = tape(4)
        self.engine = Replay(make_hello(self.bars))

    def test_next_open_is_the_fill_reference(self):
        self.engine.batch(0, self.bars[0])
        submit(self.engine, 0, [buy()])
        bar = dict(self.bars[1], o="11000000000", h="11000000000", c="11000000000", l="11000000000")
        batch = self.engine.batch(1, bar)
        fill = batch["fills"][0]
        self.assertEqual(fill["price"], str(11_000_000_000 * 10002 * (1_000_000_000_000 + 99_960_000) // (10000 * 1_000_000_000_000)))
        self.assertEqual(fill["fee_quote_units"], "40000")
        self.assertEqual(fill["fill_bar"] - fill["decided_bar"], 60000)

    def test_partial_then_full_close_reconciles(self):
        self.engine.batch(0, self.bars[0])
        submit(self.engine, 0, [buy(amount=400_000_000)])
        self.engine.batch(1, self.bars[1])
        submit(self.engine, 1, [sell(self.engine.qty // 2)])
        self.engine.batch(2, self.bars[2])
        submit(self.engine, 2, [sell(self.engine.qty, "rest")])
        self.engine.batch(3, self.bars[3])
        submit(self.engine, 3, [], True)
        metric = self.engine.finish()
        self.assertEqual(self.engine.qty, 0)
        self.assertEqual(metric["own_fills"], 3)
        self.assertEqual(sum(self.engine.episodes), metric["net_quote_units"])
        self.assertLess(metric["net_quote_units"], 0)

    def test_shared_pool_makes_second_buy_more_expensive(self):
        self.engine.batch(0, self.bars[0])
        submit(self.engine, 0, [buy("first"), buy("second")])
        batch = self.engine.batch(1, self.bars[1])
        self.assertGreater(int(batch["fills"][1]["price"]), int(batch["fills"][0]["price"]))

    def test_missing_next_bar_rejects_without_spend(self):
        self.engine.batch(0, self.bars[0])
        submit(self.engine, 0, [buy()])
        batch = self.engine.batch(1, None)
        self.assertEqual(batch["fills"][0]["reason"], "no_bar")
        self.assertEqual(self.engine.cash, self.engine.start)

    def test_same_reply_sell_proceeds_cannot_fund_buy(self):
        self.engine.batch(0, self.bars[0])
        submit(self.engine, 0, [buy(amount=900_000_000)])
        self.engine.batch(1, self.bars[1])
        submit(self.engine, 1, [sell(self.engine.qty), buy("too-much", 200_000_000)])
        batch = self.engine.batch(2, self.bars[2])
        self.assertEqual(batch["fills"][1]["reason"], "insufficient_cash")

    def test_last_order_rejected_and_flatten_excluded(self):
        self.engine.batch(0, self.bars[0])
        submit(self.engine, 0, [buy()])
        for i in range(1, 4):
            self.engine.batch(i, self.bars[i])
            submit(self.engine, i, [buy("last")] if i == 3 else [], i == 3)
        metric = self.engine.finish()
        self.assertEqual(metric["own_fills"], 1)
        self.assertEqual(self.engine.resolutions[-2]["reason"], "after_end")
        self.assertEqual(self.engine.resolutions[-1]["kind"], "flatten")
        self.assertEqual(self.engine.equities[-1], metric["final_cash_quote_units"])
        self.assertGreater(metric["max_drawdown"], 0)

    def test_subminimum_partial_sell_refused_dust_full_close_allowed(self):
        self.engine.batch(0, self.bars[0])
        submit(self.engine, 0, [buy()])
        self.engine.batch(1, self.bars[1])
        submit(self.engine, 1, [sell(self.engine.qty // 2)])
        batch = self.engine.batch(2, self.bars[2])
        self.assertEqual(batch["fills"][0]["reason"], "below_min_notional")
        submit(self.engine, 2, [sell(self.engine.qty, "full")])
        batch = self.engine.batch(3, self.bars[3])
        self.assertEqual(batch["fills"][0]["status"], "filled")

    def test_slippage_rejection_does_not_move_pool(self):
        self.engine.batch(0, self.bars[0])
        submit(self.engine, 0, [buy("reject", tolerance=0), buy("accept")])
        batch = self.engine.batch(1, self.bars[1])
        fresh = Replay(make_hello(self.bars))
        fresh.batch(0, self.bars[0])
        submit(fresh, 0, [buy("only")])
        other = fresh.batch(1, self.bars[1])
        self.assertEqual(batch["fills"][0]["reason"], "max_slippage")
        self.assertEqual(batch["fills"][1]["price"], other["fills"][0]["price"])


class PolicyBehavior(unittest.TestCase):
    def test_flat_null_volume_can_reach_activity_gate(self):
        metric, engine = simulate(tape(), CONFIG, capture=True)
        self.assertGreaterEqual(metric["own_fills"], 20)
        self.assertEqual(metric["rejected"], 0)
        self.assertLess(metric["max_drawdown"], 0.01)
        self.assertTrue(all(int(o["notional_quote_units"]) >= 100_000_000 for r in engine.replies for o in r["orders"] if o["side"] == "buy"))

    def test_duplicate_batch_is_idempotent(self):
        bars = tape()
        hello = make_hello(bars)
        policy = Policy(hello, CONFIG)
        batch = Replay(hello).batch(0, bars[0])
        before = policy.reply(batch)
        self.assertEqual(policy.reply(copy.deepcopy(batch)), before)
        self.assertEqual(len(policy.history), 1)

    def test_changed_duplicate_and_future_bars_fail_closed(self):
        bars = tape()
        hello = make_hello(bars)
        policy = Policy(hello, CONFIG)
        batch = Replay(hello).batch(0, bars[0])
        policy.reply(batch)
        batch["bars"][0]["t"] += 60000
        self.assertEqual(policy.reply(batch)["orders"], [])
        self.assertTrue(policy.halted)
        fresh = Policy(hello, CONFIG)
        self.assertEqual(fresh.reply(batch)["orders"], [])
        self.assertTrue(fresh.halted)

    def test_prefix_actions_do_not_depend_on_future_suffix(self):
        bars = tape()
        altered = copy.deepcopy(bars)
        for bar in altered[120:]:
            for key in ("o", "h", "l", "c"):
                bar[key] = str(int(bar[key]) // 2)
        _, first = simulate(bars, CONFIG, capture=True)
        _, second = simulate(altered, CONFIG, capture=True)
        self.assertEqual(first.replies[:120], second.replies[:120])

    def test_restarts_are_deterministic(self):
        bars = tape()
        first = simulate(bars, CONFIG)
        second = simulate(bars, CONFIG)
        self.assertEqual(first, second)

    def test_compact_history_is_byte_identical_to_h0(self):
        bars = tape(240)
        h0 = simulate(bars, CONFIG)
        h1 = simulate(bars, dict(CONFIG, compact_history=True))
        self.assertEqual(h1, h0)

    def test_pace_loss_guard_responds_only_after_an_actual_fill(self):
        bars = tape(4)
        close_after_drop = str(int(bars[2]["c"]) * 98 // 100)
        bars[2].update(o=bars[1]["c"], h=bars[1]["c"], l=close_after_drop, c=close_after_drop)
        hello = make_hello(bars)
        engine = Replay(hello)
        policy = Policy(hello, dict(CONFIG, pace_loss_stop_bps=60))

        first = engine.batch(0, bars[0])
        first_reply = policy.reply(first)
        self.assertEqual(first_reply["orders"][0]["side"], "buy")
        submit(engine, 0, first_reply["orders"])

        fill_batch = engine.batch(1, bars[1])
        self.assertEqual(fill_batch["fills"][0]["status"], "filled")
        fill_reply = policy.reply(fill_batch)
        self.assertFalse(fill_reply["orders"])
        submit(engine, 1, fill_reply["orders"])

        loss_batch = engine.batch(2, bars[2])
        loss_reply = policy.reply(loss_batch)
        self.assertEqual(loss_reply["orders"][0]["side"], "sell")
        self.assertEqual(loss_reply["orders"][0]["qty"], loss_batch["account"]["positions"][0]["qty"])

    def test_price_event_candidates_are_deterministic_and_protocol_bounded(self):
        bars = tape(240)
        candidates = [
            dict(CONFIG, pace_entry_rule="green-fallback", pace_fallback_requires_green=True),
            dict(CONFIG, pace_entry_rule="discount-bounce", pace_discount_bps=35,
                 pace_fallback_requires_green=True),
            dict(CONFIG, pace_entry_rule="momentum", pace_min_move_bps=2,
                 pace_fallback_requires_green=True),
        ]
        for config in candidates:
            with self.subTest(policy=config["pace_entry_rule"]):
                metric, engine = simulate(bars, config, capture=True)
                self.assertEqual(metric, simulate(bars, config))
                self.assertEqual(metric["rejected"], 0)
                self.assertTrue(all(len(reply["orders"]) <= 16 for reply in engine.replies))
                self.assertTrue(all(int(order["notional_quote_units"]) >= 100_000_000
                                    for reply in engine.replies for order in reply["orders"]
                                    if order["side"] == "buy"))

    def test_fee_stress_has_real_cost(self):
        base = simulate(tape(), CONFIG)
        doubled = simulate(tape(), CONFIG, fees=2)
        self.assertLess(doubled["net_quote_units"], base["net_quote_units"])
        self.assertGreater(doubled["fees_usdc"], base["fees_usdc"])

    def test_warmup_emits_no_orders(self):
        bars = tape()
        hello = make_hello(bars)
        hello["warmup_bars"] = 24
        _, engine = simulate(bars, CONFIG, hello, capture=True)
        self.assertTrue(all(not r["orders"] for r in engine.replies[:24]))

    def test_shallow_depth_blocks_new_exposure(self):
        metric = simulate(tape(depth=10_000_000_000), CONFIG)
        self.assertEqual(metric["own_fills"], 0)
        self.assertEqual(metric["net_quote_units"], 0)

    def test_rebound_cadence_closes_actual_lots_and_meets_flat_activity(self):
        config = dict(CONFIG, pacing_style="rebound")
        metric, engine = simulate(tape(), config, capture=True)
        self.assertGreaterEqual(metric["own_fills"], 20)
        self.assertEqual(metric["rejected"], 0)
        self.assertEqual(engine.qty, 0)
        self.assertEqual(metric["episodes"], 11)
        self.assertLess(metric["net_quote_units"], 0)

    def test_rejected_buy_does_not_count_or_start_holding_timer(self):
        bars = tape(8)
        for bar in bars[1:]:
            for key in ("o", "h", "l", "c"):
                bar[key] = str(int(bar[key]) * 2)
        hello = make_hello(bars)
        engine = Replay(hello)
        policy = Policy(hello, dict(CONFIG, pacing_style="rebound"))
        batch = engine.batch(0, bars[0])
        submit(engine, 0, policy.reply(batch)["orders"])
        batch = engine.batch(1, bars[1])
        self.assertEqual(batch["fills"][0]["reason"], "max_slippage")
        response = policy.reply(batch)
        self.assertEqual(policy.fills, 0)
        self.assertEqual(policy.pace_qty, 0)
        self.assertTrue(all(o["side"] == "buy" for o in response["orders"]))

    def test_collapse_while_invested_exits_and_latches(self):
        stress_config = risk_stress_config(CONFIG)
        bars = momentum_crash(5000)
        metric, engine = simulate(bars, stress_config, capture=True)
        self.assertTrue(any(f["status"] == "filled" and f["client_id"].startswith("core-") for f in engine.resolutions[:30]))
        self.assertGreater(engine.exposures[135], 0.55)
        # A next-open risk response cannot undo the preceding close gap.
        self.assertGreater(metric["max_drawdown"], 0.25)
        self.assertFalse(any(o["side"] == "buy" for r in engine.replies[137:] for o in r["orders"]))
        self.assertEqual(engine.qty, 0)

    def test_stdio_has_one_reply_per_batch_and_no_diagnostics(self):
        bars = tape(4)
        engine = Replay(make_hello(bars))
        messages = [engine.hello]
        for i, bar in enumerate(bars):
            messages.append(engine.batch(i, bar))
            submit(engine, i, [], i == len(bars) - 1)
        messages.append({"type": "done", "seq": 4, "reason": "end_of_data", "account": engine.account()})
        completed = subprocess.run([sys.executable, "-P", "-s", str(ROOT / "main.py")],
                                   input="\n".join(json.dumps(m) for m in messages) + "\n",
                                   text=True, capture_output=True, check=True)
        replies = [json.loads(line) for line in completed.stdout.splitlines()]
        self.assertEqual([r["seq"] for r in replies], list(range(4)))
        self.assertTrue(all(r["type"] == "reply" for r in replies))
        self.assertEqual(completed.stderr, "")


if __name__ == "__main__":
    unittest.main()
