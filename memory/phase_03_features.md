# Phase 03 — Features & Labels

status: COMPLETED
date: 2026-07-02
notebook: notebooks/03_features_labels.ipynb

## What was done
- Promoted the sector map to `utils.SECTOR_MAP` FIRST, before any feature work (per the
  carried-forward instruction from phase_01/phase_02 memory). Validated 30/30 against
  the actual fetched `data/raw/vn30_symbols.json` list with an assertion.
- Built `fwd_ret_10`/`y` (fixed 3% threshold) in one explicit cell, `groupby("ticker")`
  shift discipline throughout. Caught and fixed a real bug: `NaN >= threshold` evaluates
  to `False` (not `NaN`) under plain float comparison, so the naive `.astype(int)` cast
  silently turned unlabeled tail rows into fake `y=0`; fixed by explicitly forcing those
  rows to `<NA>`, verified with an exact-match assertion.
- Computed `y_vol` as a local, audit-only variable (never stored in `df`/`dataset`) per
  the Phase 2 decision — 91.0% agreement with `y`, confirming no need to switch.
- Built the full PLAN.md Phase 3 feature block, one cell per block, each followed by a
  reasoning cell checking NaN counts against theoretical expectations (`k×30`,
  `(window-1)×30`, etc.) and spot-checking any surprising values:
  momentum/returns (8), volatility (3), oscillators (3), trend/location (5), volume (3),
  limit-days (1), market context incl. breadth/beta_60 (10), cross-sectional rank/
  sector-relative (3), calendar (2), categoricals (`ticker`, `sector`).
- Hygiene: dropped first 252 rows/ticker (warm-up) + unlabeled tail rows; verified 0 NaN
  remained in any of the 49 columns.
- **Truncation (leakage) test:** refactored the entire feature pipeline into a
  `build_features(prices, vnindex, vn30idx)` function inside the notebook; self-verified
  it reproduces the cell-by-cell `df` bit-for-bit; then reran it on data truncated to a
  mid-sample cutoff date (MBB, 2019-07-01) and confirmed all 43 feature columns were
  identical with/without 7 years of future data — only the label changed (became NaN),
  exactly as it should.
- **Label audit:** for all 30/30 tickers, confirmed the last labeled row's forward price
  resolves exactly to that ticker's own last cached row, never beyond `END` (2026-07-02).
- Saved `data/processed/dataset.parquet`; full notebook re-executed end-to-end via
  `jupyter nbconvert --execute --inplace --ExecutePreprocessor.kernel_name=vn30-venv`;
  0 errors across 19 code cells + 21 markdown reasoning cells.

## Key results (numbers, not adjectives)
- Final dataset: **67,056 rows × 49 columns**, 30 tickers, 2015-06-25 → 2026-06-18
  (inside PLAN.md's expected 55–70k row band). File size 17.46 MB.
- Class balance: overall `y=1` **31.45%** (21,089 / 67,056); per-year range 20.5% (2015,
  partial post-warm-up) to 43.6% (2020) — all years inside PLAN.md's [15%, 55%] band.
  Matches Phase 2's 31.24% preview closely (small diff is the different date window
  after warm-up drop).
- Rows dropped: 7,560 (252×30 warm-up) + 300 (10×30 unlabeled tail) = 7,860 of 74,916.
- VPL (shortest history, listed 2025-05-13) contributes only 24 rows post-warm-up —
  expected, not a bug.
- Truncation test: 43/43 feature columns bit-identical at the (MBB, 2019-07-01) row
  whether computed on full data or data truncated to ≤2019-07-01; only `fwd_ret_10`/`y`
  differed (0.0141/0 → NaN/`<NA>`).
- Label audit: 30/30 tickers pass; every ticker's last labeled date is 2026-06-18,
  forward date lands exactly on 2026-07-02 = global `END` (all VN30 tickers share the
  same last trading session, so this collapsed to one uniform pattern, not 30 distinct
  ones — makes sense in hindsight).
- Zero NaN in any of the 49 columns of the saved dataset (verified independently after
  load, not just in-notebook).

## Decisions made and WHY
- **Sector map promoted to `utils.SECTOR_MAP` before any feature work**, exactly as
  carried forward from phase_00/01/02 memory — validated 30/30 with an assertion against
  `data/raw/vn30_symbols.json`, not just eyeballed. Also **edited `PLAN.md` itself**
  (per CLAUDE.md's new "Plan evolution" section) to replace its stale hand-written
  sector map with the validated one, with a `> CHANGED (2026-07-02, Phase 3)` trace
  explaining why (BCM/PNJ/POW aren't constituents; BSR/LPB/VPL were missing) — this is
  a data-derived correction, not a user-level decision, so no confirmation was needed.
- **Skipped `y_vol` as a real modeling column**, per the Phase 2 decision (positive rate
  stable everywhere, fallback criterion never triggered) — computed it only as a cheap,
  local, unused audit variable to double-check the decision still holds with the real
  (not preview) `fwd_ret_10`. It does (91.0% agreement).
- **ATR/RSI use Wilder/EWM smoothing (`ewm(adjust=False)`)** per PLAN.md's explicit
  allowance ("Wilder smoothing acceptable") rather than a strict rolling-window Wilder
  recursion — simpler, vectorized, and the resulting early-row bias is inside the
  warm-up window that gets dropped anyway.
- **OBV's 20-day slope approximated as a finite difference** (`diff(20)/20`) rather than
  a rolling linear-regression slope — much cheaper over 74,916 rows × 30 groups, and
  PLAN.md's wording ("OBV 20d slope") doesn't mandate a specific estimator.
- **Amihud illiquidity (`illiq_20`) included** even though PLAN.md marks it optional —
  cheap to compute, zero-volume days masked to NaN before averaging (a no-trade day is
  "no price-impact reading", not "infinite illiquidity"), rolling mean with
  `min_periods=15` tolerates a few such gaps per window.
- **No winsorizing/capping of outlier feature values** (e.g. `ret_60` max +226% for SHB
  during the COVID rebound while HNX-listed, `mom_12_1` max +785% for VIC's real 2025
  rally) — both spot-checked and confirmed as real market data, not bugs; LightGBM
  (tree-based) doesn't need bounded inputs, and PLAN.md doesn't call for capping.
- **`build_features()` kept local to the notebook, not promoted to `utils.py`** — it was
  needed specifically for the truncation test's rigor (a genuine re-run of the *entire*
  pipeline, not a simplified proxy). Whether to promote it is deferred to Phase 7
  (`07_daily_picks.ipynb`, which will need to score new incoming data) — revisit then.
- **`y` cast from nullable `Int64` to plain `int8`** only at the final save step, after
  asserting zero NaN survive the hygiene drop — smaller/cleaner dtype for LightGBM
  without carrying nullable-int overhead into later phases.

## Artifacts produced
- `utils.py`: added `SECTOR_MAP` (30 tickers → 8 sectors), validated 30/30.
- `notebooks/03_features_labels.ipynb`: full cell-by-cell workflow, 19 code + 21
  markdown cells, 0 execution errors.
- `data/processed/dataset.parquet`: the Phase 4+ modeling table (67,056 × 49).

## Open issues / doubts
- `build_features()` exists only inside the notebook (not `utils.py`) — if Phase 7 needs
  to score new/live data, either promote it then or accept re-deriving it in that
  notebook. Not blocking for Phases 4–6, which only consume `dataset.parquet`.
- `beta_60` and a few market-context columns have irregular (non-`k×30`) NaN counts
  during warm-up, traced to a handful of tickers (e.g. ACB) having cached trading dates
  slightly before VNINDEX/VN30's own start (2014-06-25) — fully explained and harmless
  (all such rows are inside the 252-day warm-up drop), but noting again in case a future
  session re-derives NaN-count expectations from scratch and gets confused by the
  non-round numbers.
- 2026 data (through 2026-06-18 in the final dataset) is again only a partial year —
  same caveat as Phase 2, don't over-read single-year 2026 stats.

## Next step
- Phase 4, `notebooks/04_baselines.ipynb`. Build the purged walk-forward validation
  framework (24 monthly folds, 11-trading-day embargo, expanding window) and the three
  baselines (constant probability, momentum rule, logistic regression) per PLAN.md.
  Promote the walk-forward + metrics functions to `utils.py` once they work — PLAN.md
  says this framework is reused verbatim in Phase 5. Load `data/processed/dataset.parquet`
  directly; no need to touch Phase 3's notebook again.
