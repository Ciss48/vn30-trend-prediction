# Phase 04 — Baselines & Purged Walk-Forward Framework

status: COMPLETED
date: 2026-07-02
notebook: notebooks/04_baselines.ipynb

## What was done
- Loaded `data/processed/dataset.parquet` (67,056 rows, 30 tickers) — matched Phase 3's
  numbers exactly (shape, date range, y positive rate 31.45%), no re-derivation needed.
- Built `purged_walk_forward_folds()`: expanding-window, monthly folds, test window =
  final 24 calendar months (2024-07 -> 2026-06). Embargo hardcoded to **11 trading days**
  (10-day label horizon + 1-day gap) rather than reusing `utils.EMBARGO` (=10), per the
  explicit off-by-one warning in PLAN.md/CLAUDE.md — using the constant directly would
  have silently reintroduced the exact bug the plan calls out.
- Proved the splitter correct with 4 explicit checks (not just eyeballed): exact
  11-trading-day gap on the real observed calendar for every fold, train strictly before
  test with no overlap, no row double-counted across test folds, and the union of all
  test folds exactly equals the last-24-months slice of the data (14,226 rows).
- Built the shared metrics bundle (`rank_ic_by_date`, `precision_at_k_by_date`,
  `compute_metrics`: AUC, average precision, rank IC mean+t-stat, precision@5-per-day)
  and validated on a synthetic perfect-ranker/random-scores pair before trusting it on
  real data.
- Built `evaluate_walk_forward(df, folds, score_fn)` harness: runs any `score_fn(train_df,
  test_df) -> scores` across all folds, returns per-fold metrics table + pooled metrics
  (pooling all test rows across all folds) + the scored pooled test frame.
- Ran 3 baselines through the harness: constant (train positive rate), momentum
  (`ret_20`, `mom_12_1` — both positive-sign only, since Phase 2 found genuine momentum
  not reversal), logistic regression (38 numeric features, ticker/sector dropped,
  StandardScaler fit per fold on train only, `LogisticRegression(max_iter=2000,
  random_state=42)`).
- Investigated a surprising result rather than shrugging it off: Baseline 1's pooled AUC
  (0.4275) was NOT 0.5 as PLAN.md's "by construction" note implies. Traced it to a real,
  non-bug artifact — see Decisions below.
- Promoted `purged_walk_forward_folds`, `rank_ic_by_date`, `precision_at_k_by_date`,
  `compute_metrics`, `evaluate_walk_forward` to `utils.py`. Verified the promotion (not
  just copy-paste) by reimporting `utils` fresh (`importlib.reload`) and rerunning both
  the splitter and the logistic-regression baseline through the `utils.*` versions,
  asserting identical fold masks/cutoffs and identical pooled + per-fold metrics.
- Full notebook re-executed end-to-end via `jupyter nbconvert --execute --inplace
  --ExecutePreprocessor.kernel_name=vn30-venv`; 0 errors across 11 code cells + 21
  markdown reasoning cells.

## Key results (numbers, not adjectives)
- **Folds:** 24, months 2024-07 -> 2026-06. Train grows 52,540 -> 66,336 rows
  (expanding window). Test rows per fold 420-667; total test rows across all folds
  14,226 (21.2% of the full dataset).
- **Baseline 1 (constant = train positive rate):** per-fold AUC = exactly 0.5000 for
  all 24 folds (min=mean=max=0.5000) — the "by construction" sanity floor holds at the
  per-fold level. Pooled AUC = 0.4275 (differs from 0.5 — see Decisions). Rank IC
  undefined (NaN) by design: zero within-date score variance. Pooled precision@5 = 0.256
  (≈ average base rate).
- **Baseline 2a (momentum `ret_20`):** pooled AUC 0.5216, fold-mean AUC 0.4943
  (fold_auc_std 0.1125). Pooled rank IC = 0.0083, t=0.61 (not significant) — much weaker
  than Phase 2's full-history rank IC of +0.0314 (t=6.20, `memory/phase_02_eda.md`).
  Pooled precision@5 = 0.358.
- **Baseline 2b (momentum `mom_12_1`):** pooled AUC 0.5150, fold-mean AUC 0.5405
  (fold_auc_std 0.1376). Pooled rank IC = 0.0283, t=1.87 (borderline). Pooled
  precision@5 = 0.353. Better than `ret_20` on rank IC in this specific window.
- **Baseline 3 (logistic regression, 38 numeric features):** pooled AUC **0.5763**
  (top of PLAN.md's expected 0.52-0.58 band), fold-mean AUC 0.5625 (fold_auc_std 0.0840,
  range 0.4075-0.7270). Pooled rank IC = 0.0137, t=0.95 (not significant). Pooled
  precision@5 = **0.369** (best of all baselines). No convergence warnings across 24
  fold fits (`max_iter=2000` sufficient).
- **Feature-count note:** the actual numeric-feature set used for logistic regression is
  38 columns (all derived features, excluding `date/fwd_close_10/fwd_ret_10/y` and raw
  `open/high/low/adj_close/volume`, and excluding `ticker`/`sector`). This is 5 less than
  `memory/phase_03_features.md`'s headline "43 features" — traced to that figure loosely
  including `ticker`+`sector` (+2=40) and evidently some raw price columns in its count;
  not a data problem, just a looser count in that earlier summary. Not consequential —
  this session's count (38) is derived directly from the actual saved columns.

## Decisions made and WHY
- **Embargo hardcoded to 11 trading days inside the splitter function itself**, not read
  from `utils.EMBARGO` (=10) — PLAN.md is explicit the real gap is 10 (horizon) + 1
  (purge) = 11, and reusing the stale constant would have silently reintroduced exactly
  the off-by-one bug PLAN.md calls out as a known trap. `utils.EMBARGO` is left unchanged
  at 10 (it still correctly documents the label horizon overlap); the splitter's
  `embargo_trading_days=11` default is the one actually used everywhere.
- **Pooled-vs-per-fold AUC can legitimately diverge, and both are reported** — root
  cause investigated (not ignored) for Baseline 1's pooled AUC (0.4275 vs the "0.5 by
  construction" expectation): per-fold AUC is exactly 0.5 for every fold (proven), but
  pooling turns a "constant" score into a step function across folds (each fold's own
  train positive rate, drifting 0.313-0.323 as the expanding window grows), and that
  tiny drift happens to rank-correlate (here, inversely) with much larger month-to-month
  true base-rate swings (0.05-0.58). Same phenomenon reappears with non-constant scores
  (`ret_20`: fold-mean AUC 0.494 vs pooled 0.522; `mom_12_1`: 0.541 vs 0.515) — pooled
  AUC additionally credits cross-month structure that fold-mean AUC (within-month only)
  doesn't see. Decision: report and reason about BOTH numbers for every model, including
  Phase 5's LightGBM, rather than picking one and hiding the discrepancy.
- **Momentum baseline: only positive-sign scores (`ret_20`, `mom_12_1`), no `-ret_20`
  variant** — PLAN.md's conditional for scoring the negated version only applies "if
  Phase 2 found reversal"; Phase 2 found genuine momentum (+0.0314 rank IC, t=6.20), so
  the negated variant was correctly skipped, not an oversight.
- **Logistic regression: dropped `ticker`/`sector` entirely** rather than one-hot
  encoding them — PLAN.md explicitly allows either option ("drop ticker or one-hot it").
  Dropping avoids the unseen-category problem at test time for very-short-history tickers
  (e.g. VPL, listed 2025-05-13, might not appear in an early fold's train set) and keeps
  this baseline focused on what the numeric technical/market-context features alone can
  do — a per-ticker fixed effect is a different, separate question, not needed for a
  baseline PLAN.md describes simply as "logistic regression on all numeric features."
  StandardScaler fit fresh per fold on that fold's train data only (no leakage).
- **Framework promotion verified with a real re-run, not assumed from copy-paste** — same
  discipline as Phase 3's truncation test: reimported `utils` fresh mid-notebook
  (`importlib.reload`), reran the splitter and the full logistic-regression baseline
  through the `utils.*` functions, and asserted bit-identical fold masks/cutoffs and
  metrics before calling the promotion done.

## Artifacts produced
- `notebooks/04_baselines.ipynb`: 11 code cells + 21 markdown reasoning cells, 0
  execution errors, full cell-by-cell build with reasoning after every cell per
  CLAUDE.md's mandatory workflow.
- `utils.py`: added `purged_walk_forward_folds`, `rank_ic_by_date`,
  `precision_at_k_by_date`, `compute_metrics`, `evaluate_walk_forward` (plus the new
  top-level imports `numpy`, `pandas`, `scipy.stats`, `sklearn.metrics.roc_auc_score`/
  `average_precision_score` needed by these functions). `SECTOR_MAP` and all Phase
  0-3 constants unchanged.
- No new files under `data/processed/` — Phase 4 is validation/baselines only, no
  predictions saved yet (that's a Phase 5 deliverable per PLAN.md).

## Open issues / doubts
- **Rank IC is not statistically significant on its own for any baseline in this
  specific 24-month test window** (best t-stat is `mom_12_1`'s 1.87, still below the
  usual |t|>=2 bar) even though AUC for logistic regression (0.576) looks respectable.
  This means the cross-sectional ranking signal — the thing that actually matters for a
  top-k trading strategy per PLAN.md — is genuinely weak in this specific recent window,
  even where AUC looks fine. Phase 5 should watch rank IC significance carefully, not
  just AUC, when judging whether LightGBM adds real value.
- Pooled-vs-per-fold AUC divergence (documented above) needs to be interpreted
  consistently in Phase 5 — report both, and don't let a favorable pooled number alone
  drive the "beats baseline" conclusion if fold-mean tells a different story.
- The 38-vs-43 feature count discrepancy against Phase 3's summary is cosmetic (this
  session's count is the ground truth, directly derived from `dataset.parquet`'s actual
  columns) but worth a mental note in case a future session tries to reconcile the two
  numbers and gets confused.
- Logistic regression already sits at the top of PLAN.md's expected AUC band (0.576 vs.
  0.52-0.58) — sets a real bar; Phase 5's LightGBM needs to either lift rank IC
  meaningfully above this window's ~0.01-0.03 baseline range or show materially better
  fold-to-fold stability (beat logistic regression's fold_auc_std of 0.084), or the
  honest conclusion may be that LightGBM doesn't add much beyond a simple linear model
  here — a valid, reportable outcome per CLAUDE.md, not a failure to fix.

## Next step
- Phase 5, `notebooks/05_lightgbm.ipynb`. Use `from utils import
  purged_walk_forward_folds, compute_metrics, evaluate_walk_forward, rank_ic_by_date,
  precision_at_k_by_date` directly — the framework is verified and reused verbatim, no
  need to rebuild it. Baseline to beat: **logistic regression, pooled AUC 0.576, pooled
  rank IC 0.014 (t=0.95, n.s.), fold_auc_std 0.084, precision@5 0.369**. Follow PLAN.md's
  Phase 5 steps in order: conservative starting LightGBM params -> full walk-forward run
  and comparison -> modest tuning ONLY on pre-test-window data -> mandatory shuffled-label
  leakage test (expect AUC ~0.48-0.52) -> SHAP on the last fold -> regression variant
  comparison by rank IC -> save `data/processed/predictions.parquet` for Phase 6.