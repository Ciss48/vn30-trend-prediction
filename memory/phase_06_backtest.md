# Phase 06 — Backtest

status: COMPLETED
date: 2026-07-07
notebook: notebooks/06_backtest.ipynb

## What was done
- Loaded `data/processed/predictions.parquet` (14,226 rows, Phase 5's tuned LightGBM
  classifier walk-forward test predictions) and `data/raw/prices_daily.parquet` /
  `data/raw/index_VNINDEX.parquet` for execution prices and the VN-Index benchmark.
- Built the master trading calendar from VNINDEX's own sessions (500 days,
  2024-07-01 → 2026-07-02 — exactly 10 extra trading days past the last prediction date,
  which turned out to be just enough for every rebalance to get a complete, untruncated hold).
- Built the v1 rebalance schedule per PLAN.md exactly: every 10 trading days, signal at
  close of t, execute at close of t+1, top-5 by `prob`. 49 rebalances, 0 truncated periods.
- Found and fixed a real data gap before simulating: BSR had an 8-day trading halt
  (2025-01-07→2025-01-16) inside the backtest window — forward-filled (assume flat/no
  return during a halt). VPL's 214 missing days are all pre-IPO (2025-05-13) and confirmed
  harmless (VPL is never actually selected — its post-warm-up history starts too late).
- Implemented `simulate_topk_strategy()`: a general, reusable long-only top-k engine
  (day-by-day dollar-value simulation, not a periodic reset) — held positions drift
  freely and are NEVER re-traded while still selected ("no churn cost", per PLAN.md,
  implemented literally: no cost AND no weight-reset for continuing holds); only tickers
  entering/leaving the target set incur buy (0.25%) / sell (0.35%) costs; a newly
  selected name whose entry-day return is ≥6.8% in absolute value is treated as an
  unfillable limit-day gap and that slot sits in cash for the whole holding period.
  Mechanically verified via an exact day-0 arithmetic check (start NAV = 0.9975 =
  5 × 0.2 × (1−0.0025) to the decimal) and an independent naive cost-drag cross-check
  (11.77pp naive vs 11.06pp actual, cell 12).
- Ran the v1 strategy (top-5, 10-day rebalance) → daily NAV curve, 2024-07-02→2026-06-22.
- Built three benchmarks over the identical window: (a) VN-Index buy & hold; (b) random-5
  picks run through the **same** `simulate_topk_strategy` engine (same costs/fill logic),
  200 seeds; (c) equal-weight-30 (ex-VPL, which wasn't listed at t=0) static buy & hold,
  no rebalancing, no costs (passive reference, same convention as VN-Index).
- Computed the full metrics table (total return, CAGR, annualized vol, Sharpe rf=0, max
  drawdown, hit rate/rebalance, avg turnover, total cost drag, random-5 percentile rank)
  and per-year return breakdown for strategy vs VN-Index vs equal-weight-30.
- Plots: equity curves overlay, drawdown chart, per-rebalance-return histogram +
  random-5 distribution histogram.
- Sensitivity (one variant per cell, no grid-search, per PLAN.md): top-3 vs top-5 vs
  top-8; 10-day vs 5-day rebalance; no floor vs an expanding past-only 70th-percentile
  probability floor (a deliberate, documented deviation from PLAN.md's literal "train-set
  70th percentile" — no per-fold training probability distributions were ever persisted
  from Phase 5, so the floor uses only strictly-earlier test-period predictions instead,
  which preserves the actual no-lookahead property even though it isn't genuine train data).
- Wrote an explicit honest-verdict markdown cell addressing survival-of-costs, which
  regime the edge comes from, and what breaks it.
- Full notebook re-executed end-to-end via `jupyter nbconvert --execute --inplace
  --ExecutePreprocessor.kernel_name=vn30-venv`; 0 errors across 20 code cells + 22
  markdown cells; final metrics numerically identical to the incremental build (fully
  reproducible, no hidden kernel-state dependency).

## Key results (numbers, not adjectives)

**Main strategy (v1: top-5, 10-day rebalance) vs benchmarks, 2024-07-02→2026-06-22:**

| metric | Strategy (top-5) | VN-Index B&H | Equal-weight-30 B&H |
|---|---|---|---|
| total return | 73.95% | 46.32% | **75.02%** |
| CAGR | 32.94% | 21.62% | 33.36% |
| annualized vol | 27.67% | 19.32% | **20.37%** |
| Sharpe (rf=0) | 1.17 | 1.11 | **1.52** |
| max drawdown | **−24.32%** (2026-03-24) | −18.11% (2025-04-09) | −16.58% (2025-04-09) |
| hit rate / rebalance | 68.75% (n=48) | — | — |
| avg turnover / rebalance | 41.22% | — | — |
| total cost drag | **11.06 pp** (1.9509 gross → 1.7351 net) | — | — |
| beats random-5 (200 seeds) | **98.5%** (PLAN.md bar: ~90%+) | — | — |

- Random-5 (200 seeds) final-NAV distribution: mean 1.157 (+15.7%), std 0.203 — far below
  both the strategy and equal-weight-30, because random-5 redraws an independent 5-stock
  set every period and so rarely captures a winner's *full* multi-period compounding run,
  unlike buy-and-hold or the model's persistent re-selection (GVR alone picked in 32/49
  rebalances, 65% — Phase 5's SHAP finding that `vol_20`/`atr_14` dominate explains the tilt
  toward the highest-volatility names, since the label is an absolute +3% threshold).
- **Per-year breakdown — the whole edge over equal-weight-30 lives in 2025:**
  2024 (H2 only): strategy −0.55% vs EW30 +2.87% (roughly flat, no edge either way).
  **2025 (full year): strategy +96.12% vs EW30 +58.28%, a +37.8pp edge.**
  **2026 (H1 only): strategy −10.58% vs EW30 +7.01%, a −17.6pp reversal.**
- Sensitivity: top-8 (Sharpe 1.26, vol 25.0%, DD −25.0%) > top-5 (1.17) > top-3 (Sharpe
  0.78, total return only +44.2% — concentration into the "best" 3 names hurt, not helped).
  5-day rebalance: total return +111.1%, Sharpe 1.53 (large in-sample improvement, NOT
  adopted — flagged as needing independent re-validation, not just re-slicing 10-day
  predictions). Expanding-floor variant (70th pctl, past-only): +81.2% return, Sharpe 1.28
  (modest, real improvement; floor rarely binds — 43/49 rebalances still get the full top-5).

## Decisions made and WHY
- **`simulate_topk_strategy` implements "no churn cost" literally as "no trade at all"**
  for continuously re-selected names (no cost AND no weight-reset), rather than a
  periodic-equal-weight-reset-but-zero-cost scheme — the literal reading matches PLAN.md's
  wording exactly and is the simplest, most defensible mechanic. Documented as a deliberate
  simplification: dollar weights can drift away from 1/k between trades, same as any real
  buy-and-hold-until-sold book.
- **Fill-risk (limit-day check) applies only to new entries, not continuing holds** — a
  held position doesn't need a new order, so there's nothing to fail to fill. Only a
  genuinely new buy can be blocked.
- **BSR's 8-day 2025-01 gap forward-filled; VPL's pre-IPO gap left as NaN** — ffill is a
  standard, lookahead-safe convention for a real trading halt; VPL's leading NaNs are
  provably never referenced (confirmed: VPL is never selected in any of the 49 rebalances).
- **Equal-weight-30 and VN-Index benchmarks carry no transaction costs** — they're passive
  reference points (buy-and-hold), not strategies with turnover, so this is not an unfair
  comparison; random-5 (the benchmark PLAN.md explicitly wants compared on a cost-equal
  footing) *does* go through the identical cost/fill engine as the real strategy.
- **Probability floor uses an expanding, past-test-only percentile instead of a genuine
  train-set percentile** — no per-fold training probability distributions were persisted
  from Phase 5 (out of scope to re-derive by refitting models here); the substitute
  preserves the actual no-lookahead invariant (only strictly-earlier data used at every
  point in time) even though it isn't literally "training data." Documented explicitly in
  the notebook as a deviation from PLAN.md's letter, not its spirit — CLAUDE.md's ratchet
  rule (never weaken validation) is satisfied since no future information is used.
- **5-day rebalance and the probability-floor variant are reported but NOT adopted as the
  new default**, despite both looking better in-sample — PLAN.md explicitly warns against
  tuning backtest variants against the single test window ("that's overfitting too"); v1
  (10-day, top-5, no floor) remains the primary, reported result. This is a genuine
  restraint decision, not an oversight: the notebook computes and shows the better numbers
  but explicitly declines to declare them a fix.
- **Did not chase the top-3 underperformance or try to "fix" 2026's reversal** — both are
  reported as honest findings (concentration hurts here; the edge is regime-dependent),
  consistent with CLAUDE.md's "a negative result, properly validated, is a valid outcome."

## Artifacts produced
- `notebooks/06_backtest.ipynb`: 20 code cells + 22 markdown reasoning cells, 0 execution
  errors, built and verified cell-by-cell via a persistent Jupyter kernel (not just a
  single end-to-end script), then re-verified with a full fresh `nbconvert --execute` pass
  producing numerically identical results.
- No new files under `data/processed/` or changes to `utils.py` — Phase 6's simulation
  engine (`simulate_topk_strategy`, `compute_curve_metrics`, `build_schedule`, pick-fn
  helpers) lives only in the notebook, matching Phase 5's precedent for notebook-specific,
  non-framework helpers (unlike Phase 4's `purged_walk_forward_folds`/`compute_metrics`,
  which were promoted because Phase 5 explicitly reused them verbatim — nothing in Phase 7
  is currently expected to reuse Phase 6's backtest engine verbatim, so promotion was not
  done; revisit if `07_daily_picks.ipynb` ends up needing a live paper-trading simulator).

## Open issues / doubts
- **The strategy's entire advantage over a trivial equal-weight-30 buy-and-hold comes from
  a single year (2025)** and fully reverses in the following six months (2026 H1). Phase 7's
  report/go-no-go should treat this as the central caveat, not a footnote — the pooled
  2-year headline numbers alone would materially overstate how reliable the edge is.
- **Concentration risk is real and structural, not incidental**: the model persistently
  favors a handful of the highest-volatility VN30 names (GVR in 65% of rebalances) because
  the label is an absolute +3% threshold (Phase 5's SHAP finding). This drives higher vol
  and deeper drawdown than either passive benchmark. A volatility-aware position-sizing or
  sector-diversification constraint is a natural, evidence-based Phase 7 candidate — not
  implemented here since PLAN.md's v1 spec doesn't call for it and it would be a new
  strategy design, not a backtest of the existing model output.
- **5-day rebalance and the probability-floor variant both look attractively better than
  v1** but neither has been independently validated (they reuse the same 10-day-horizon
  `prob` predictions, just resliced/filtered) — if Phase 7 wants to pursue either
  seriously, the honest path is re-running Phase 4/5's walk-forward validation at that
  cadence/threshold, not adopting these backtest-only numbers directly.
- The max-drawdown date for the strategy (2026-03-24) landing on Phase 5's independently
  flagged "2026-03 consistently wrong-signed month" is a reassuring cross-check for data
  integrity (two unrelated computations agree), but also underlines that this specific
  window's bad regime is a real, material trading risk, not just a validation-metric
  curiosity — worth keeping in mind if any future session is tempted to explain away a
  weak recent result.
- Top-8 beating top-5 on every risk-adjusted metric (while matching return) is a legitimate,
  evidence-based observation worth acting on in a v2 design — but PLAN.md's acceptance
  criteria for this phase only asks that it be "checked without over-optimizing," so no
  change was made to the reported primary result.

## Next step
- Phase 7: `REPORT.md` + go/no-go decision. Use this phase's full metrics table, per-year
  breakdown, and the "edge over random/index but not over equal-weight-30, concentrated in
  2025" verdict as the central result to report. Decide phase-2 extensions in priority
  order per PLAN.md (foreign flow features, volatility-scaled/multi-horizon labels,
  historical VN30 membership, deep sequence models, `07_daily_picks.ipynb`) — given this
  phase's findings, a volatility-aware position-sizing variant or a wider (top-8-style)
  book would be a well-motivated first candidate if a "go" is reached, ahead of anything
  requiring new data sources.
