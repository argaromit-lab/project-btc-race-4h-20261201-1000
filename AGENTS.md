# Project contract

This is a paper-only entry for https://make.fun/bounty/btc-race-4h-20261201-1000.
Work directly in this directory. Use Python standard library only. Author all
strategy source here; never import another entry or the global research skill.

`main.py` implements the streaming policy and is the complete runtime. It may
read only its committed `config.json`. `research.py` is offline development
tooling and must never be imported by the runtime. No market data belongs in
the submitted tree. Both dev and race use exactly the same causal policy.

Official rules require dev net PnL > 0, at least 20 own filled race orders,
buy notional >=100 USDC, and race maximum drawdown <=25%. Final liquidation
does not count as an own fill. Next-open execution, integer accounting,
fees, directional slippage and shared within-batch pool impact all apply.

Read the frozen research plan before experiments. Preserve every comparison;
freeze config before inspecting the terminal internal holdout. A failed
holdout remains a failure and cannot be fixed by selecting against it.

Validation: `python -B -m unittest discover -s tests -v`; official
`grade-local --driver docker` runs twice in fresh containers. Keep bulky logs
and private/transcript artifacts in ignored `.makefun-kit/`. Reports must
distinguish local development checks, synthetic tests and official results.

Do not push, publish or submit until the user sends `lanjut submit` in a
subsequent turn. Do not change accounts, credentials or payout settings.
