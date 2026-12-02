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

## Optimization cycle V3 — public references and local-low pacer

The configured project-history location `G:\bounties\_history\btc-race-4h-20261201-1000`
was checked separately. It contains only the workspace file, with no additional
research or race data.

### Public comparison

- Retrieved the public dev leaderboard at `2026-12-02T06:54:52.550143Z`;
  the response SHA-256 is
  `8c6164a5d38502806d6a9afe2a7a068d50a860ba69fce7a28613ab604e24a00b`.
  Top 20 metadata is under
  `G:\kits\btc-race-4h-20261201-1000-samples\leaderboard-top20-dev-metadata-live.json`;
  the inspected Top 1 leaderboard screenshot is
  `G:\kits\btc-race-4h-20261201-1000-top1.png`.
- Top 1 exact public dev metrics: +150.753842 USDC, 299 fills, 0.2392328%
  drawdown, 48.0878% exposure, and +120.953550 USDC at 2x fees. Top 2 and 3
  report +150.753646 and +150.753520 USDC, 300/299 fills, about 0.239% DD,
  roughly 48.1% exposure, and +120.95–120.97 USDC at 2x fees.
- Rows 4–20 also display about +151 USDC with 297–300 fills. Several entrant
  titles mention exact-DP dev schedules, impact splitting, or dip accumulation;
  these are unverified titles. Source and action logs were withheld; no peer
  source or actions were requested or copied. All scores are same-day dev
  results, not final race results.
- Current requirements retrieved at `2026-12-02T06:56:43.858878Z` confirm no
  `strict_transcripts` field and `transcripts_witnessed.applies=false`.
  Transcripts remain required for a submission. No recording or upload was
  created in this local research cycle.

### Frozen V3 experiment

- H0 was anchored before evaluating the H2 grid. It matches all 1,440 replies
  from the saved official Docker action log exactly. H0 preterminal net was
  +4.258636 USDC; full dev was +4.948128 USDC, 32 fills and 0.2145419% DD.
- H1 was carried forward as rejected: compact history preserved actions but
  improved median policy time only 1.59%, below the predeclared 5% threshold.
- H2 tested the nine preregistered combinations of local-low lookback 6/12/24
  and fair-value discount 0/15/30 bps. None passed the preterminal gates. The
  best objective was lookback 12 / discount 15 bps, with +2.300772 USDC
  combined preterminal net, below H0's +4.258636. Its validation nets (-1.077607,
  -1.103680) were worse than H0 (-0.429180, -0.260312); its third aligned
  240-bar block had only 18 fills. No H2 variant was promoted.
- H3 was skipped because H1 failed and H2 did not qualify. The selected
  configuration remains the original H0 `config.json` (raw file SHA-256
  `adeb12f9353d88d6e85e444d0bce45ea64d7a9c85d3fff9818fc124ebb0d01e5`; its
  canonical JSON digest is `fecc9e5f05b289e88f418a3f8397390b02c26de714779468e673711f8d134cd3`).
  The low-bounce source/test experiment was reverted from runtime and retained
  as `.makefun-kit/upgrade-v3-low-bounce.patch` with the local report and
  harness.
- The frozen H0's reused terminal diagnostic remains -1.561090 USDC; it is not
  fresh OOS and was not used to select a candidate. The synthetic forced-core
  shock tests measured 30.2959% DD for a 50% gap, 59.9438% for a 99% gap, and
  52.6512% with a simultaneous depth collapse. These scenarios block the
  predeclared <=25% stress gate; they are synthetic diagnostics, not forecasts.

### Final verification

- After reverting the failed H2 mutation, the active H0 policy passed all
  23 unit tests. Two separate fresh Docker `grade-local` invocations both
  returned `valid=true`, `compliant=true`, L1 replay passing, +4.948128 USDC,
  32 fills, 0.002145419 DD, and +3.023382 USDC at 2x fees. Both action hashes
  are `c9487709228517803578956de0cad4e2b5291aad47f1016a83746f019fdc59f4`;
  both result hashes are `1eae29c04fc01ca1c9482ee1091c7cfa76a9e6a8e7060460c6ada9afb74bd2f3`.
- The H2-only test run initially exposed one incorrectly chosen negative test
  vector. After correcting that assertion, all 24 candidate-branch tests
  passed; the branch was then reverted because the measured gates failed.
- These are local dev grades, not submissions. The CLI marks prize eligibility
  false because no transcript bundle was supplied; no race run was performed.
  No external publication, push, or submission occurred.
- Detailed notes, preregistration, references, candidate results, test logs and
  both official outputs are in ignored `.makefun-kit/upgrade-v3-*` artifacts.

## Optimization cycle V4 — risk-budgeted core

This is a separate, preregistered sizing experiment. It changes only the core
exposure cap in candidate configs; no runtime source or active config changed.
The terminal slice was not simulated. Train and validation data remain reused
from earlier cycles, so this is exploratory evidence, not fresh OOS.

| Core cap | Preterminal net | 2x-fee closed-loop | 50% gap DD | 99% gap DD | Depth-collapse DD | Fills in each aligned block |
|---:|---:|---:|---:|---:|---:|---:|
| 20% | +2.494656 | -0.942213 | 10.21% | 20.18% | 14.02% | 22 / 22 / 22 / 22 |
| 25% | +2.496462 | -0.939546 | 10.21% | 20.18% | 14.02% | 22 / 22 / 22 / 22 |
| 30% | +2.829916 | -0.484280 | 10.21% | 20.18% | 14.02% | 22 / 22 / 22 / 22 |
| 40% | +3.423240 | -0.038679 | 20.29% | 40.15% | 33.14% | 22 / 22 / 22 / 22 |
| 60% (H0) | +4.258636 | -0.038679 | 30.30% | 59.94% | 52.65% | 22 / 22 / 22 / 22 |

The forced-inventory stress cases confirm that 20–30% caps bring the three
synthetic shock DDs below 25%, while preserving block activity. Every cap fails
the preregistered positive 2x-fee preterminal gate. At 40%, the more severe gap
and depth-collapse gates fail; H0 at 60% fails all three. Therefore no cap is
promoted, H3 is skipped, `config.json` stays at 60%, and the V3 failed terminal
result remains unchanged.

The first harness run hit the prior stress helper's fixed >55% exposure
assertion; the risk harness was changed to assert that the tested policy
actually held core inventory before the shock. A second harness-only call-name
error was corrected. The final harness completed all five caps; all run logs
and the frozen report are preserved under ignored `.makefun-kit/upgrade-v4-*`.
