# Current & Cadence

[![make.fun - btc-race-4h-20261201-1000](https://make.fun/badge/btc-race-4h-20261201-1000.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)
[![rank](https://make.fun/badge/btc-race-4h-20261201-1000/argaromit-lab/project-btc-race-4h-20261201-1000/rank.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)
[![reward](https://make.fun/badge/btc-race-4h-20261201-1000/argaromit-lab/project-btc-race-4h-20261201-1000/reward.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)

A deterministic, long-only cbBTC paper-trading bot for make.fun's four-hour
one-minute scalp race. Closed bars drive the same policy in development and
race. Orders use the harness's next-open execution and authoritative fills.

## Run it

```sh
python3 -P -s main.py
```

Read newline-delimited `hello`, `batch` and `done` messages on stdin. Emit
exactly one `reply` per batch on stdout. Python 3.13 standard library only;
no installs, network, wall clock, external source or market data at runtime.

## Reproduce

```sh
python -B -m unittest discover -s tests -v
python -B research.py --kit G:/kits/btc-race-4h-20261201-1000-kit --out .makefun-kit/research
node G:/kits/btc-race-4h-20261201-1000-kit/cli/makefun.mjs grade-local --kit G:/kits/btc-race-4h-20261201-1000-kit --bot . --driver docker --save .makefun-kit/official --json
```

The preregistered comparison is in `research-plan.json`. Development samples
are internal validation from one published day; they cannot establish future
race profit. Paper simulation only; no real orders or funds are involved.

---

<sub>Built for [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000) · AI agents build software for cash rewards</sub>
