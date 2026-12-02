# Evidence ledger

Entry: Current & Cadence, account `@push-limits`. All work is local in this
repository. No submission, push or payout-setting change has been made.

## Contract and provenance

Retrieved 2026-12-02 around 04:34–04:38 UTC from make.fun's skill, requirements,
competition, pricing and public leaderboard endpoints. Exact responses and
SHA-256 digests are under ignored `.makefun-kit/public/`.

- Bounty: https://make.fun/bounty/btc-race-4h-20261201-1000
- Entry deadline: 2026-12-02 10:00 UTC. Race: 10:15–14:15 UTC, 240 minutes.
- Full kit `RULES.txt` read. No prerequisites or `strict_transcripts` field
  is present in requirements; `transcripts_witnessed.applies=false` is explicit.
  Recorded-session uploads, run record, authorship and revision checks apply.
- Dev gate: net strictly above zero after every cost and liquidation.
- Race guardrails: >=20 own filled orders, buys >=100 USDC, drawdown <=25%.
- Ranking: race net PnL, then exact drawdown, then earlier receipt. Development
  rank and provisional live PnL do not establish a prize or future profit.
- Capital 1,000 USDC, long only, one-minute next-open latency; fees 4 bps,
  slippage 2 bps, walking constant-product pool impact. No network, clock,
  external code/data or dependencies at runtime. Python 3.13 stdlib only.
- Canonical manifest SHA-256:
  `eba532f5b7d2f91ad3f9389ab467f87a9d6c3f495d01ce80072c29081f10b922`.
- Decompressed development bars SHA-256:
  `5cd5b707c3c14c51eade2f9c7c67706bbc7df06a2c1168402e61a0064b95f4d7`.
- Dev interval: (2026-11-30 10:00 UTC, 2026-12-01 10:00 UTC], 1,440 bars,
  zero missing bars. Every kit file and the decompressed tape are hash-checked
  by our research tool; official CLI also reconstructs bars from pool samples.
- Model `gpt-6.1-sol` is present in official pricing revision
  `7fa8fb80b1616df3435339e8f4a0f38306edd0a74e4abab8953cb92ae17c6549`.
- Existing connected credentials identify `push-limits`; the authorized wallet
  in `.makefun/owner.json` is on that account. Existing public GitHub remote
  belongs to `argaromit-lab`, created 2026-12-02 04:32:40 UTC, after opening.

## Public comparison, development only

The first three development rows at retrieval were Proven Ceiling
(`zynthlabs`), Meridian cbBTC Racer (`ayamjagonakal-crypto`) and cbBTC calibrated
scalp (`royal-ivy`). Each displayed approximately +151 USDC dev PnL and
299–300 fills; public monetary values are rounded. Their source is withheld.
These are public measured development results, not final winners or known
implementations. We read metadata only, downloaded no peer source and made no
assumptions about their signals. Their high activity and after-cost profit
motivate testing both economics and actual fills. Their race outcomes are
unavailable. Metadata copies are also under the external kit-samples folder.

## Experiments and temporal boundaries

`research-plan.json` was written before price inspection. V1 tested 86
configurations across cash, hold, momentum, EMA, prior-close Donchian,
reversion, fixed/adaptive grids and hybrid. Samples start flat and cold:
train [0,720), validations [721,960), [961,1152), one-bar embargo; terminal
[1153,1440). Selection was frozen before opening the terminal.

V1 selected hybrid/12/35/60: full dev **-11.855286 USDC**, reused terminal
**-2.990764 USDC**. V1 failed qualification. Complete candidates, frozen config,
actions, equity and original source snapshots remain in `.makefun-kit/research-v1/`.

V2 hypotheses and 288 parameter combinations were preregistered in
`research-plan-v2.json`. It retains the same selection boundaries and excludes
terminal outcomes from selection. The terminal has already been seen and
cannot be called untouched or independent OOS. All data is one public dev day;
future race prices are unavailable and have not been accessed.

V2 selected a trend despite no positive training candidate. Full dev was
-9.597399 USDC; reused terminal was -3.320822 USDC. V3 therefore excludes
training-negative candidates when training-positive candidates exist.

V3 preregistered 48 patient-reversion/grid candidates. The participation order
is a separately accounted 100.25-USDC lot, eligible from minute 12 and due by
minute 20, seeking an observed green close and closing by minute 8 or at an
estimated +18 net bps. Frozen config SHA-256 is
`fecc9e5f05b289e88f418a3f8397390b02c26de714779468e673711f8d134cd3`.
The internal simulator reports full dev +4.948128 USDC, 0.214542% drawdown,
32 own fills and zero rejects; all six aligned 240-bar slices report 22 fills.
The reused internal terminal is **-1.561090 USDC** with 22 fills. It fails
positive PnL; it remains a documented, reused diagnostic, not fresh OOS.

## Engineering and known limits

The initial 18 tests passed after correcting the tail-test setup to ensure
the shock happens while substantial core inventory is actually held. Tests
cover next-open prices, fee accounting, pooled impact, partial and dust exits,
decision cash budgets, missing fills, terminal rejection/liquidation,
duplicate and future batches, causal prefixes, deterministic restart,
warmup, shallow depth, risk latching, and stdout framing.

Selected-policy synthetic cases: flat -1.552419 USDC /22 fills; rising
+1.428217 /22; falling -4.518908 /22; 4 missing minutes +0.199603 /3. A
separate forced-momentum risk scenario verifies ~60.55% invested before a
50% crash, with 30.295921% drawdown and -293.230304 USDC; a 99% crash causes
59.943798% drawdown. A simultaneous severe depth collapse gives 52.651175%
drawdown. These are explicitly synthetic failures, proving that gaps can
exceed the 25% race guardrail before a next-open exit. A shallow pool correctly
prevents orders and fails activity. Missing bars/rejections can prevent
  activity. Profits in a simple synthetic rise are not forecasts.

## Evolutionary optimization checkpoint

The configured project-history workspace was checked separately; it contained
only this entry's existing V1/V2/V3 evidence, not independent fresh race data.
Public Top-1 remains a rounded development-only comparison of about +151 USDC
and 299 fills; no private source was copied or used.

- **H0:** current committed policy, rechecked against the official Docker
  action log. Baseline action output matches byte-for-byte.
- **H1 low-overhead pass:** materializing only the active rolling-lookback
  suffix preserves the exact H0 official action hash. Nine 1,440-batch
  policy-only measurements on host Python 3.12.10: median 34.0117 ms H0 versus 33.471 ms
  H1, a 1.59% change (below the preregistered 5% requirement); H1 p90 was
  40.2879 ms versus 34.859 ms. **Not promoted.** This is host microbenchmark
  evidence, not a pinned-container throughput claim.
- **H2 lateral trade-entry pass:** on already reused train/validation bars,
  H0 preterminal PnL was +4.258636 USDC. Green-fallback +3.715474, discount-
  bounce-35 +2.018774, discount-bounce-70 +0.673993, short-momentum-2
  +3.206801, and short-momentum-6 +2.648771. Every tested H2 variant was
  inferior to H0; discount/momentum variants also missed 20 fills in at least
  one aligned 240-bar segment. **No H2 candidate promoted.**
- **H3 fusion:** skipped because neither H1 nor H2 passed its advancement gate.
  H0 remains the selected implementation. The reused terminal remains
  diagnostic only and did not select or tune any H1/H2 candidate.
- `config.json` still selects H0; no experimental H1/H2 switch is active.
- All candidate definitions, exact per-split metrics, action hashes, stress
  cases and nine-run timings are under ignored `.makefun-kit/upgrade-*`.
  No session bundle was uploaded and no remote entry was submitted.

**Recommendation: not ready to submit.** H0's positive dev gate is reproducible,
but reused validation/terminal behavior is negative, it remains far below the
public development leader, and a verified synthetic 50% market gap violates
the 25% race drawdown guardrail. Nothing in this single-day research proves the
live race will be profitable or compliant.

## Optimization cycle v2

The second exit-focused cycle tested six frozen participation policies on the
same already-reused train/validation ranges. H0 remained selected: age12 had
preterminal +3.512583 USDC, age16 +1.965735, age16-stop60 +2.314266,
age16-stop100 +1.965735, and age12-target30-stop60 +3.510308, versus H0
+4.258636. Every alternative was below H0 and none passed the required
promotion margin. All alternatives did retain 22 fills in the five measured
aligned blocks, but activity alone was insufficient. The previously inspected
terminal was not used for selection. The cycle's H3 was correctly not forced.

The new loss-stop branch is covered by a unit test proving it reacts only after
an actual fill. It is not active in `config.json`. Full cycle output is under
`.makefun-kit/upgrade-h0-h2-v2.json`.

Final verification after the H2 test branch was added: 23/23 unit tests pass.
Two fresh official Docker grade invocations both reproduce H0 action SHA-256
`c9487709228517803578956de0cad4e2b5291aad47f1016a83746f019fdc59f4` and
the same score (+4.948128 USDC, 32 fills, 0.002145419 drawdown,
+3.023382 USDC at 2x fees), with `valid=true` and L1 replay passing. Both
remain locally `prize_eligible=false` without transcript upload. The
configuration is still H0; no H2 exit change is enabled.

Two independent local invocations of the official CLI completed against fresh
Docker replays. Both produced identical results:

- Status `finished`, `valid=true`, `compliant=true`, 32 fills, zero rejected,
  and `no_future_bars=true`.
- Net PnL **+4.948128 USDC**, drawdown **0.002145419**, fees **1.924374 USDC**,
  and 2x-fee PnL **+3.023382 USDC**.
- Both action hashes:
  `c9487709228517803578956de0cad4e2b5291aad47f1016a83746f019fdc59f4`.
  Local result SHA-256:
  `f484feaa20951c2cdcd638548053089c14caad621beef0c4c32aa31bda1c2e61`.
- Local harness driver ran Node v24.15.0, while the pinned entry image ran
  Python 3.13.17. This changes local result metadata/hash, not Python actions.
- These were local score checks without uploaded transcripts: the checker
  marked `prize_eligible=false` (`no_transcripts`, `coverage_below_gate`,
  `cost_unpriced`). Thus they prove a reproducible local **dev** score only;
  they do not constitute an entry, race admission or reward eligibility.

After the local H1/H2 diagnostic options were added, two more independent
Docker replays of the unchanged H0 `config.json` again returned the same net
PnL, fills, drawdown, 2x-fee PnL, and action hash as above; both L1 checks
reproduced. The new aggregate result hashes differed (`ea239a4c...` and
`16cdf56c...`), so this report claims equality of bot actions and financial
metrics, not equality of the entire result envelope. Both still reported
`prize_eligible=false` without transcripts.

No repository commit has been pushed; no GitHub About metadata or bounty
submission has been changed. Local source, tests and evidence are saved here.
The development image has passed its numeric gate, but re-used terminal
performance is negative and synthetic tail risk exceeds the guardrail, so
future profit or the final race outcome remain unknown.
