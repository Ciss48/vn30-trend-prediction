# Phase 05 — LightGBM Model

status: COMPLETED
date: 2026-07-02
notebook: notebooks/05_lightgbm.ipynb

## What was done
- Loaded `data/processed/dataset.parquet` (67,056 rows, matches Phase 3/4 exactly).
  Feature set: the same 38 numeric features Phase 4's logistic regression used (raw
  `open/high/low/adj_close/volume` deliberately excluded — not comparable across tickers
  of very different price scales), PLUS `ticker`/`sector` as native LightGBM categoricals
  (an option logistic regression couldn't take without one-hot/unseen-category risk).
- Built `split_train_val()` for early stopping: last ~10% of a fold's train dates as val,
  with a 10-trading-day gap before it, using the exact same index-gap convention as
  `utils.purged_walk_forward_folds` (caught and fixed a real off-by-one here — see below).
- Ran the full 24-fold walk-forward (`utils.evaluate_walk_forward`, reused verbatim) with
  PLAN.md's conservative starting params, then with a tuned config selected via purged CV
  on pre-test-window data only (12 folds inside 2015-06→2024-06, disjoint from the main
  2024-07→2026-06 test window).
- Ran the mandatory shuffled-label leakage test — caught a genuinely surprising result
  (single shuffle AUC 0.547, outside PLAN.md's 0.48-0.52 band) and resolved it properly by
  building a null distribution from 20 repeated shuffles instead of trusting one draw.
- Ran SHAP (`TreeExplainer`) on the last fold's model; verified shap-value self-consistency
  via raw-margin reconstruction; reasoned about the top-15 features.
- Ran the regression variant (`LGBMRegressor` on `fwd_ret_10`, same tuned hyperparameter
  family, same folds), compared by rank IC per PLAN.md, kept the classifier.
- Saved `data/processed/predictions.parquet` (14,226 rows: date, ticker, prob, fwd_ret_10,
  y) from the chosen tuned classifier's full walk-forward run.
- Full notebook re-executed end-to-end via `jupyter nbconvert --execute --inplace
  --ExecutePreprocessor.kernel_name=vn30-venv`; 0 errors across 17 code cells (sequential
  execution_count 1-17) + 26 markdown reasoning cells.

## Key results (numbers, not adjectives)

**Comparison table (all on the same 24-fold, 2024-07→2026-06 walk-forward):**

| metric | logistic (Phase 4) | LightGBM conservative | LightGBM tuned (final) | LightGBM regressor |
|---|---|---|---|---|
| pooled AUC | 0.5763 | 0.5380 | 0.5724 | 0.5497 |
| fold-mean AUC | 0.5625 | 0.5377 | 0.5582 | 0.5176 |
| fold_auc_std | 0.0840 | 0.0910 | 0.0917 | (not the deciding metric) |
| pooled rank IC | 0.0137 (t=0.95, n.s.) | 0.0285 (t=2.00) | **0.0385 (t=2.63, significant)** | 0.0342 (t=2.77) |
| fold-mean rank IC | n/a | 0.0325 | **0.0445** | 0.0378 |
| pooled precision@5 | 0.369 | 0.332 | 0.349 | (not the deciding metric) |

- **Tuned config** (chosen via pre-test-window purged CV grid search, 27 combos):
  `num_leaves=15, min_child_samples=200, feature_fraction=0.8` (vs. conservative-default
  `31/100/0.8`) — pre-test CV rank IC 0.074 (t=4.70), clearly and robustly the top config
  (2nd place 0.065, same `min_child_samples=200`/`feature_fraction=0.8`, only differing on
  `num_leaves=31`). More regularization helped, confirming the "anti-overfit" framing.
- **Leakage test**: single shuffle AUC = 0.547 (surprising, outside 0.48-0.52). Resolved
  via 20 repeated shuffles on the representative fold (2025-06, `folds[11]`): AUC range
  0.399-0.584, **mean 0.4974, std 0.0487** — dead-centered on 0.5. No leakage; the fold is
  just too small (~600 rows, ~30/day, cross-sectionally correlated) for a single shuffle
  to reliably land in a narrow band. PLAN.md updated with a `> CHANGED` trace (validation
  strengthened: judge by mean-of-repeated-shuffles, not one draw — never weakened).
- **SHAP (last fold, 2026-06, `best_iteration_=6`, a shallow fold-specific model)**: top
  drivers are `vol_20`, `atr_14`, `dist_ma200`, `ticker`, `dist_252_low`, `breadth_ma20`,
  `vol_10`, `vn30_vol_20`, `month`, `illiq_20`, `obv_slope20`, `vn30_ret_20`, `macd_hist`,
  `beta_60`, `ret_60`. Higher volatility (`vol_20`/`atr_14`) pushes toward y=1 (sensible:
  the label is an absolute +3% threshold, so higher-vol names clear it more easily
  regardless of direction). Trend/location (`dist_ma200`, `dist_252_low`) and market
  breadth also push toward y=1 when strong — consistent with Phase 2's genuine-momentum
  (not reversal) finding. Reconstruction check (`expected_value + sum(shap) == raw
  margin`) passed exactly (diff ~2e-16). Short-horizon momentum features (`ret_1`...
  `ret_20`, `mom_12_1`) were NOT in this fold's top 15 — flagged as fold-specific, not a
  general claim (this fold's model is unusually shallow), not re-litigated further.
- **Regression variant**: fold 0 alone showed `best_iteration_=1` (near-constant
  predictions) — genuine property of `fwd_ret_10` as an L2 target (fat-tailed, train std
  0.072, range -35%/+87% on fold 0; a few outliers dominate squared error and any fit past
  round 1 raises validation MSE faster than it lowers it) — NOT a bug (verified: only `l2`
  was evaluated, `first_metric_only` worked correctly). This was NOT representative of the
  full walk-forward: pooled rank IC 0.034 (t=2.77) is real and significant. Classifier
  still wins on both pooled and fold-mean rank IC by a modest, consistent margin.
- **Off-by-one bug caught and fixed** in `split_train_val()`: an initial version used
  exclusive Python slicing that produced an 11-trading-day gap instead of the intended 10
  — fixed to mirror `purged_walk_forward_folds`'s exact inclusive-cutoff index convention.
- **`first_metric_only` bug caught and fixed**: LightGBM's `early_stopping` callback
  defaults to requiring ALL monitored metrics (here, the auto-added `binary_logloss`
  alongside the requested `auc`) to simultaneously stop improving before firing. Without
  `first_metric_only=True`, this silently froze training at `best_iteration_=1` (a
  near-constant 1-tree model) even though AUC kept improving for 50+ more rounds. Fixed by
  adding `first_metric_only=True` to every `lgb.early_stopping(...)` call in this notebook
  (classifier and regressor). This is a general LightGBM gotcha worth remembering for any
  future model in this project that combines multiple eval metrics with early stopping.

## Decisions made and WHY
- **Added `ticker`/`sector` as native categoricals** (the one feature-set difference vs.
  Phase 4's logistic regression) — a fair, structural advantage unique to tree models
  (logistic regression had to drop them to avoid one-hot dimensionality/unseen-category
  risk for short-history tickers like VPL); not an unfair leg-up.
- **Excluded raw `open/high/low/adj_close/volume`** from the numeric feature set, matching
  Phase 4 exactly — these are not scale-comparable across tickers even for tree splits.
- **`first_metric_only=True` on every early-stopping callback** — see bug above; without
  it, both the classifier and regressor would silently underfit to ~1 boosting round.
- **`split_train_val` gap convention matched exactly to `purged_walk_forward_folds`** — see
  bug above; avoids a second, subtly different embargo definition living in the same
  notebook as the (correct) framework-level one.
- **Tuning grid run on a separate, disjoint 12-fold purged CV strictly inside the pre-test
  period (2015-06→2024-06)**, never touching 2024-07+ — per PLAN.md's explicit
  "never tune against the test window" rule. Picked by rank IC (PLAN.md's stated
  criterion), refit once, reran the main 24-fold walk-forward exactly once with the tuned
  config — no further grid search against the real test window.
- **Shuffled-label leakage test upgraded from a single shuffle to 20 repeated shuffles**,
  judged by the mean — see bug/surprising-result above. Logged as a `> CHANGED` trace in
  PLAN.md (validation strengthening, never weakening, per CLAUDE.md's ratchet rule).
- **Kept the classifier over the regressor** — PLAN.md's stated criterion (rank IC) favors
  the classifier on both pooled (0.0385 vs 0.0342) and fold-mean (0.0445 vs 0.0378)
  aggregation, a modest but consistent margin on both.
- **Judged the model on rank IC significance, not just AUC**, per the explicit brief for
  this session and Phase 4's finding that no baseline reached |t|>=2 on this window — the
  tuned LightGBM classifier is the first model in this project to do so (t=2.63 pooled).
- **Did not try to "fix" the regression variant's L2 early-stopping** (e.g. switching to a
  rank-based custom eval metric) even though it plausibly would have helped — PLAN.md's
  spec for the regression variant doesn't call for a different early-stopping methodology
  than the classifier's, and the resulting comparison (classifier still wins, regressor
  still competitive/significant) is an honest, informative result on its own, not a
  broken experiment that needed rescuing.

## Artifacts produced
- `notebooks/05_lightgbm.ipynb`: 17 code cells + 26 markdown reasoning cells, 0 execution
  errors, full cell-by-cell build with reasoning after every cell.
- `notebooks/shap_summary.png`: SHAP summary plot for the last fold's model (embedded in
  the notebook's own cell output too, via `jupyter nbconvert --execute`).
- `data/processed/predictions.parquet`: 14,226 rows, columns `date, ticker, prob,
  fwd_ret_10, y` — the chosen LightGBM classifier's (tuned config) walk-forward test
  predictions, for Phase 6.
- `PLAN.md`: one `> CHANGED` trace added to the Phase 5 leakage-test bullet (repeated-
  shuffle mean vs. single-shuffle band — see above).
- No changes to `utils.py` — the Phase 4 framework (`purged_walk_forward_folds`,
  `compute_metrics`, `evaluate_walk_forward`, `rank_ic_by_date`, `precision_at_k_by_date`)
  was reused verbatim, exactly as instructed; no new functions were promoted from this
  notebook (LightGBM-specific helpers like `split_train_val`/`fit_lgbm_classifier` are
  specific to this notebook's experiment structure, not generic reusable framework code
  the way Phase 4's functions were — Phase 6 only needs `predictions.parquet`, not these).

## Open issues / doubts
- **`fold_auc_std` is still slightly worse than logistic regression** (0.092 vs 0.084) —
  LightGBM is not more *stable* fold-to-fold than the simpler linear baseline, even though
  it is more right *on average* on the ranking metric that matters. Phase 6's backtest
  should watch per-year/per-regime performance carefully, not assume uniform behavior.
- **precision@5 (0.349) still trails logistic regression (0.369)** — this is the metric
  closest to the actual top-5 backtest strategy, and LightGBM doesn't win on it despite
  winning on rank IC. Worth flagging explicitly in Phase 6 rather than assuming the rank-
  IC win automatically translates into a better top-5 portfolio.
- **Same bimodal, regime-dependent fold pattern as Phase 4's baselines persists** (e.g.
  2026-03 rank IC -0.319→-0.273 t≈-6 to -7.5 across every model tried so far, a
  consistently and significantly *wrong-signed* month) — this is a property of the market
  window, not a single model's flaw, but Phase 6 should check whether the backtest result
  is dominated by a few strong/weak months rather than being uniformly earned.
- **SHAP was only inspected on one fold** (2026-06, an unusually shallow 6-tree model) —
  its "volatility/trend dominates, momentum absent" picture is explicitly NOT claimed to
  generalize to all 24 folds' models. A future session could check feature importance
  stability across multiple folds if that becomes decision-relevant.
- **Regression-vs-classifier per-fold disagreement** (different folds are each model's
  strong/weak months) hints an ensemble might beat either alone — explicitly out of scope
  for Phase 5 ("keep whichever ranks better"), flagged only as a Phase 7 extension idea,
  not pursued here.
- `LGBM_PARAMS`/`LGBM_PARAMS_TUNED`/`LGBM_REG_PARAMS` and the fit/score helper functions
  live only in the notebook, not `utils.py` — intentional (see Artifacts above); if Phase
  7's `07_daily_picks.ipynb` needs to refit this exact model on new data, it will need to
  either reimport from this notebook's logic or have it promoted then.

## Next step
- Phase 6, `notebooks/06_backtest.ipynb`. Load `data/processed/predictions.parquet`
  (14,226 rows: date, ticker, prob, fwd_ret_10, y) — this is the LightGBM classifier's
  (tuned config) walk-forward test predictions, ready to convert into a realistic
  long-only top-5 strategy per PLAN.md's Phase 6 spec (10-day rebalance, execution at
  close of t+1, costs, limit-day fill risk, benchmarks vs. VN-Index/random-5/equal-weight-
  30). Watch precision@5 and the regime-dependence (bimodal fold pattern, esp. 2026-03)
  flagged above when interpreting the backtest's year-by-year breakdown.