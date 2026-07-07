# Phase 07 — Report and go/no-go

status: COMPLETED
date: 2026-07-07
notebook: none (report phase per PLAN.md — no notebook)

## What was done
- Synthesized Phases 0–6 (all already-completed `memory/phase_*.md` files, read at session
  start) into `REPORT.md` at the project root: data/method summary, a baselines-vs-model
  results table (Phase 4/5), a backtest-vs-benchmarks results table + per-year breakdown
  (Phase 6), an explicit limitations section, and a stated go/no-go verdict with reasoning.
- Made the go/no-go call directly (not deferred to the user via AskUserQuestion) — this is
  the Phase 7 deliverable itself (PLAN.md: "a clear go/no-go on paper trading"), not a
  change to one of the five user-level locked design decisions in PLAN.md section 0, so no
  confirmation gate applied. The verdict is clearly flagged as a recommendation for the
  user to weigh in on, not an autonomous action (nothing irreversible was done — no capital
  deployed, no `07_daily_picks.ipynb` built).
- Ranked Phase-2 extensions in priority order based on evidence actually produced in this
  project (not just copying PLAN.md's listed order), including one recommendation
  (wider/vol-aware position sizing) that isn't one of PLAN.md's original Phase-2 categories
  but is directly implied by Phase 6's own sensitivity results and is free to test (reuses
  existing predictions, no new data/modeling).

## Key results (numbers, not adjectives)
- Verdict: **conditional no-go for real capital; qualified go for continued paper-trading /
  shadow tracking only**, pending a position-sizing redesign (see below).
- Reasoning is entirely traceable to Phase 6 numbers already in `memory/phase_06_backtest.md`:
  strategy beats random-5 at the 98.5th percentile and beats VN-Index B&H (73.95% vs 46.32%
  return, Sharpe 1.17 vs 1.11), but loses to equal-weight-30 B&H on every risk-adjusted
  metric (Sharpe 1.17 vs 1.52, max DD −24.3% vs −16.6%) despite similar raw return; the
  entire edge over equal-weight-30 is concentrated in 2025 (+37.8pp) and reverses in 2026 H1
  (−17.6pp).
- Priority-ranked Phase-2 list (full reasoning in `REPORT.md`): (0) free re-test of a
  wider/vol-aware book using existing predictions — highest priority, no new data needed;
  (1) volatility-scaled/multi-horizon label, motivated by Phase 6's unvalidated 5-day-rebalance
  sensitivity finding (Sharpe 1.53 in-sample); (2) foreign buy/sell flow features — likely
  highest-value NEW information per the original plan's own note; (3) historical VN30
  membership (survivorship-bias fix); (4) deep sequence models — now eligible (LightGBM
  shows a real, significant edge) but ranked lowest given small data size (~67k rows) and
  that the core problem (regime-dependence) is unlikely to be architecture-driven;
  (5) `07_daily_picks.ipynb` — explicitly deferred per PLAN.md's "only after a go" rule.

## Decisions made and WHY
- **Did not soften the verdict to a clean "go"** despite the strategy's large positive
  raw total return (+73.95%) — CLAUDE.md's "honest reporting" rule and the ratchet rule
  (never let validation look better than it is) apply to the final report exactly as much
  as to any earlier phase; the equal-weight-30 comparison and the 2025-vs-2026 reversal are
  the two facts that most directly bear on capital-allocation risk, so both are surfaced
  prominently rather than buried under the bigger, more flattering absolute-return number.
- **Did not call it a flat "no-go" either** — the model clears two of the three benchmark
  bars convincingly (random selection, passive index) and Phase 4/5 established the ranking
  signal is statistically significant, not noise. A flat "no-go" would overstate the
  negative finding as much as a flat "go" would overstate the positive one.
- **Elevated a position-sizing fix (wider top-8 / vol-aware book) above every PLAN.md
  Phase-2 category** — this is the one recommendation not explicitly listed in PLAN.md's
  Phase 7 extension menu, added because Phase 6's own sensitivity cells already show
  directional evidence for it (top-8 matches top-5's return with better Sharpe/drawdown)
  and it requires zero new data collection or modeling, making it strictly higher
  expected-value-per-effort than any of PLAN.md's listed extensions.
- **Ranked deep sequence models last** despite them now being formally "eligible" per
  PLAN.md's stated condition ("only if LightGBM shows a real edge," which it does) —
  the edge is modest and regime-dependent, and the dataset (~67k rows) is small for a deep
  model; more/better features (foreign flow) or better risk management (item 0) are judged
  higher-value uses of effort than a model-architecture change at this stage.

## Artifacts produced
- `REPORT.md` (project root): the full 1-2 page report — data/method, both results tables,
  limitations, go/no-go verdict, prioritized Phase-2 extension list.
- No code/notebook artifacts (Phase 7 is a synthesis/report phase per PLAN.md, no notebook
  specified). No changes to `utils.py`, `PLAN.md`, or any `data/` files.

## Open issues / doubts
- The go/no-go verdict is a recommendation, not a unilateral decision — the user may want
  to weigh in, especially on whether "qualified go for paper-trading only" is an acceptable
  next step or whether they'd rather prioritize the position-sizing fix (item 0 above)
  before even paper-trading the current v1 book.
- All Phase-2 priorities are based on a single 24-month, single-regime-dominated OOS
  window (Phase 6's central caveat) — if the user wants higher confidence before picking a
  Phase-2 direction, extending the OOS test window (more years, once more data accrues) is
  an alternative to any of the five listed extensions, though it requires only waiting, not
  new engineering.
- This closes out PLAN.md's Phase 0–7 sequence as originally scoped. Any further work is,
  by definition, a Phase-2 extension (see priority list) or a direct response to user
  feedback on this report, not a "next phase" in the original numbered sequence.

## Next step
- Awaiting user direction: either (a) proceed with Phase-2 priority (0) — re-test/adopt a
  wider or vol-aware position-sizing variant as the new "v1.1" backtest before revisiting
  the capital question, (b) pick a different Phase-2 extension from the priority list,
  (c) proceed straight to `07_daily_picks.ipynb` for paper-trading despite the conditional
  verdict (user's call to make, per PLAN.md — "only after a go", and this session's go is
  qualified), or (d) something else the user has in mind that isn't in PLAN.md's original
  extension menu.
