# Phase 02 — EDA

status: COMPLETED
date: 2026-07-02
notebook: notebooks/02_eda.ipynb

## What was done
- Loaded `data/raw/prices_daily.parquet` (74,916 rows, 30 tickers) — no re-download.
- Computed `ret_1` (daily return, groupby(ticker) before pct_change) and answered all 7
  PLAN.md Phase 2 questions, each as one code cell + one markdown reasoning cell:
  1. Per-ticker daily return stats (mean/std/skew/min/max, annualized).
  2. Limit-day analysis (`|ret_1| >= 6.8%`) per ticker and per year.
  3. Liquidity analysis using turnover (volume × close) in billion VND, not raw share
     volume; full-sample vs. last-252-day liquidity ranking comparison; rolling-60d
     turnover time series plot for 3 most/least liquid names.
  4. Daily-return correlation heatmap across all 30 tickers, ordered by a **provisional
     sector map** built from the real fetched VN30 list (not PLAN.md's stale one).
  5. VNINDEX price (log scale) + drawdown chart with 2018/COVID/2022 regime shading.
  6. Label preview: built `fwd_ret_10` and `y` (3% threshold) exactly as PLAN.md
     specifies (temporary, will be rebuilt properly with leakage tests in Phase 3);
     positive rate overall, per year, per ticker.
  7. Signal-existence check: per-date Spearman rank IC of `ret_20` vs `fwd_ret_10`,
     averaged across ~2,973 dates, plus per-year breakdown.
- Wrote a findings-summary markdown cell at the end of the notebook.
- Full notebook re-executed end-to-end via
  `jupyter nbconvert --execute --inplace --ExecutePreprocessor.kernel_name=vn30-venv`;
  verified 0 errors across all 16 code cells.

## Key results (numbers, not adjectives)
- **Return stats:** annualized vol mostly 24–38%; 5 tickers (GVR 47.1%, BSR 46.8%,
  VPL 40.0%, LPB 39.0%, VRE 38.8%) are outliers with `min`/`max` exceeding ±7% —
  traced to pre-HOSE-migration HNX(±10%)/UPCOM(±15%) trading, confirmed not a data bug.
- **Limit days:** 2.04% of all ticker-days overall. Year rate ranges 0.23% (2019, calm)
  to 4.74% (2026 partial) / 3.81% (2022, full year peak); crisis years (2018, 2020,
  2021, 2022, 2025) run 3–6x the calm-year baseline. Top limit-day tickers: GVR (119),
  BSR (93), SHB (88), VIC (81), SSI (79).
- **Liquidity:** median daily turnover ranges 9.4bn VND (SAB) to 184bn VND (VHM); all
  30 names far above what a top-5 strategy needs. Zero-volume days negligible (0–5 per
  ticker, max 0.23%). Full-sample vs. recent-252d liquidity rank shifts up to 19
  positions (e.g. SHB: rank 20 → rank 1) — confirms liquidity grew ~100–1000x
  market-wide since 2014.
- **Correlation:** median pairwise daily-return correlation across all 30 tickers =
  **0.352**. Sector blocks (14 banks; VHM/VIC/VPL/VRE real estate; GAS/PLX/BSR energy)
  show visibly elevated within-block correlation on top of that market-wide floor.
- **Regimes:** 2018 correction, COVID crash (Feb–Mar 2020), 2022 bear market (peak
  1,529 → trough 912 = **−40.3%**, matching PLAN.md's "≈−35%" estimate) all clearly
  present, plus bull runs 2016–18 and 2023–26 (new ATH ~1,870 by mid-2026). All-time
  max drawdown from running peak = **−45.3% on 2020-03-24** (2018 ATH never fully
  recovered before COVID hit, so the two crises chain into one drawdown).
- **Label balance:** 74,616 labeled rows (74,916 − 300 = 30 tickers × 10-day tail with
  no forward label, exact match). Overall positive rate **31.24%**. Per-year range
  23.24% (2014 partial)–43.58% (2020); per-ticker range 23.02% (VNM)–39.45% (GVR).
  All years and all tickers inside PLAN.md's [15%, 55%] flag band — no outliers.
- **Signal check:** mean daily rank IC(`ret_20`, `fwd_ret_10`) = **+0.0314**, t=6.20
  across 2,973 dates, 54.7% of days positive → genuine **momentum**, not reversal.
  Per-year IC mostly +0.05 to +0.09 (2014–16, 2019–21, 2025) but flips negative in
  2022 (−0.045, the bear market) and 2026 (−0.024, partial year); 2017/2023 ≈ 0.

## Decisions made and WHY
- **Used `close` directly as `adj_close`** everywhere (no separate adjusted-price
  column exists) — Phase 1 already verified `close` is adjustment-clean.
- **Liquidity measured as turnover (volume × close in billion VND), not raw share
  volume** — share prices differ >10x across tickers, so raw volume isn't comparable.
  Confirmed unit: `close` is in **thousand VND** (e.g. recent ACB close=22.65 →
  22,650 VND, VHM close=150.4 → 150,400 VND, both realistic), so
  `turnover_billion_VND = volume * close / 1e6`. Recording this conversion explicitly
  since it's easy to get wrong by 1000x (an earlier draft cell did, caught by a
  sanity-check on the resulting magnitudes before finalizing).
- **Built a provisional sector map locally in the notebook** (banks/real_estate/
  consumer/materials/energy/tech/securities/aviation, 30/30 tickers assigned, asserted
  against the actual ticker list) rather than writing it into `utils.py` yet — PLAN.md
  assigns the `utils.py` promotion to Phase 3, and this map is provisional/regroupable.
  See "Open issues" below for the exact mapping to carry forward.
- **Decision: keep the fixed 3%-threshold label `y`, skip `y_vol`.** Both per-year and
  per-ticker positive rates are stable and well inside the healthy band — PLAN.md's
  volatility-scaled fallback criterion (a year <15% or >55%) was never triggered.
- **No blocking data-quality issues found** — proceeding straight to Phase 3 rather
  than pausing for any fix.

## Artifacts produced
- `notebooks/02_eda.ipynb` (16 code cells + reasoning markdown cells, fully executed,
  0 errors). Not saved to disk: embedded matplotlib PNGs (liquidity time series,
  correlation heatmap, VNINDEX regime/drawdown chart) live only in the notebook's
  cell outputs, not exported separately.
- No new files under `data/processed/` — Phase 2 is analysis-only per PLAN.md; the
  real `dataset.parquet` is a Phase 3 deliverable.

## Open issues / doubts
- **Sector map must be promoted to `utils.py` in Phase 3** (carried forward from
  phase_00/phase_01). Exact mapping validated here (30/30 tickers, asserted):
  - banks (14): ACB BID CTG HDB LPB MBB SHB SSB STB TCB TPB VCB VIB VPB
  - real_estate (4): VHM VIC VRE VPL
  - consumer (4): MSN MWG SAB VNM
  - materials (2): HPG GVR
  - energy (3): GAS PLX BSR
  - tech (1): FPT · securities (1): SSI · aviation (1): VJC
- Limit-day threshold (6.8%) is a uniform HOSE-±7% proxy; 5 tickers have pre-migration
  HNX/UPCOM history where the true limit was ±10%/±15% — noted but not fixed (same
  decision as Phase 1: not worth a permanent exchange-aware utility unless a later
  phase's fill-risk modeling specifically needs it).
- Momentum IC sign-flips in bear/choppy years (2022, 2026) — feature engineering
  (Phase 3) and modeling (Phase 5) should lean on market-context features to let the
  model condition on regime rather than trusting momentum unconditionally.
- 2026 data is only a partial year (through 2026-07-02) — treat 2026-only stats
  (limit-day rate 4.74%, IC −0.024) as provisional, not a full-year read.

## Next step
- Phase 3, `notebooks/03_features_labels.ipynb`. Build `fwd_ret_10`/`y` for real (with
  the mandatory truncation/leakage tests this time, unlike Phase 2's temporary
  preview), then all features per PLAN.md's feature block. Promote the sector map
  above into `utils.py` first (verify it still matches `data/raw/vn30_symbols.json`
  before use — the list could in principle change if re-fetched, though Phase 0/1
  fetched it once and cached it).
