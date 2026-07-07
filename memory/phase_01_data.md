# Phase 01 — Data download

status: COMPLETED
date: 2026-07-02
notebook: notebooks/01_data_download.ipynb

## What was done
- Fetched VN30 constituent list via `vnstock.api.listing.Listing(source="VCI").symbols_by_group("VN30")`;
  saved to `data/raw/vn30_symbols.json` with fetch date.
- Downloaded daily OHLCV for all 30 tickers + VNINDEX + VN30 index via
  `vnstock.api.quote.Quote(symbol=..., source="VCI").history(start="2015-01-01", end=today, interval="1D")`.
  Discovered vnstock's community edition truncates OHLCV history to the last 8
  years starting from the *second* vnstock API call in a Python process (first
  call in a fresh process always returns full history). Worked around it by
  fetching each ticker/index in its own subprocess (one `.venv/bin/python -c`
  call per symbol) — see `_FETCH_SCRIPT` / `fetch_and_cache_ticker_subprocess`
  in the notebook. User explicitly chose this workaround over accepting the
  8-year cap or pausing for a paid tier (see AskUserQuestion decision in this
  session).
- Ran the adjustment check (HOSE ±7% limit basis) on the combined long dataframe.
- Found and fixed a real data bug: VHM had 972 rows of pre-listing placeholder
  data (2013-08-19 → 2018-05-16) — thin/frozen OTC-style trading (only 95
  non-zero-volume days out of 972, price frozen at fixed values for hundreds of
  rows, one single-trade-driven 500%+ swing) that is not real market data.
  Dropped everything before VHM's real HOSE IPO date (2018-05-17).
- Ran the missing-session/gap check against the VNINDEX trading calendar.
- Saved cleaned combined dataset to `data/raw/prices_daily.parquet`.

## Key results (numbers, not adjectives)
- vnstock version 4.0.4, source VCI, via `vnstock.api.quote.Quote` / `vnstock.api.listing.Listing`.
- 30/30 VN30 tickers cached; VNINDEX + VN30 index cached.
- "First call in fresh process" data ceiling: ~3,003 trading days (~12 years,
  starting ~2014-06) for tickers listed before that — irrelevant to this
  project since PLAN.md only requires data from 2015-01-01, well inside that
  window. Tickers listed after ~2014-06 get their true full history (row
  counts line up almost exactly with real HOSE IPO dates, e.g. VJC 2,335 rows
  from 2017-02-28 ≈ its real Feb-2017 listing).
- Final combined dataset: **74,916 rows, 30 tickers, 2014-06-18 → 2026-07-02**,
  columns `date, ticker, open, high, low, close, volume`.
- Adjustment verdict: **prices are adjusted.** Evidence: VNM/FPT/HPG (heavy
  cash-dividend payers) show 0 close-to-close moves >7.5% across ~11 years
  each (would show dozens if unadjusted). Residual >7.5% days (ACB 13, SHB 55,
  VIB 15, LPB 17, GVR 15, BSR 50 before cleaning) are explained by these
  tickers trading on HNX (±10% limit) or UPCOM (±15% limit) before migrating
  to HOSE — all such days fall before each ticker's known HOSE-migration date
  (e.g. ACB's last flagged day is 2020-06-01, consistent with its Dec-2020
  HNX→HOSE move); zero anomalies appear in the HOSE-listed era for any of them.
- VHM data bug: 972 rows dropped (2013-08-19 → 2018-05-16); VHM's usable
  history now starts 2018-05-17 (its real IPO date), 2,031 rows.
- Missing-session gaps: small, max 10 (LPB) out of ~2,180 expected sessions;
  the only tickers with any gaps (LPB, BSR, VIB, GVR, ACB) are exactly the
  ones that migrated exchanges — consistent with a migration-day settlement
  pause, not a data problem. Zero-volume days: 0-5 per ticker (VRE highest).

## Decisions made and WHY
- Used `vnstock.api.quote.Quote` / `vnstock.api.listing.Listing` (new unified
  module), not the deprecated `Vnstock().stock()` class — see phase_00_env.md.
- **User decision (asked via AskUserQuestion):** work around vnstock's 8-year
  community-edition truncation via one subprocess per ticker, rather than
  accepting the shrunk window or pausing to evaluate a paid API key. Rationale
  given to the user: it only uses the SDK's public, documented `.history()`
  call (no auth bypass, no scraping of private endpoints); it just avoids an
  in-memory nag counter that resets per-process. This gets the full ~11-year
  window PLAN.md assumes instead of an 8-year one, including the 2018
  correction regime Phase 2 wants to see.
- Dropped VHM's pre-2018-05-17 rows entirely rather than trying to salvage any
  of it — inspected the raw data directly (volume, price distribution) and
  confirmed it's thin pre-IPO/OTC-style trading, not comparable market data;
  keeping it would poison momentum/volatility features in Phase 3.
- Did not build an exchange-and-period-aware price-limit threshold (HNX ±10% /
  UPCOM ±15% / HOSE ±7%) as a permanent utility — the one-time investigation
  was enough to reach the adjustment verdict; per-fold work in later phases
  doesn't need this level of granularity. If a future phase (e.g., backtest
  limit-day fill-risk modeling) needs it, revisit using each ticker's
  HNX/UPCOM → HOSE migration date.

## Artifacts produced
- `data/raw/vn30_symbols.json`
- `data/raw/{TICKER}.parquet` for all 30 VN30 tickers
- `data/raw/index_VNINDEX.parquet`, `data/raw/index_VN30.parquet`
- `data/raw/prices_daily.parquet` (final combined, cleaned dataset — 74,916 rows)
- `notebooks/01_data_download.ipynb` (full cell-by-cell workflow with reasoning)
- Jupyter kernel `vn30-venv` registered for the project venv (needed to execute
  notebooks with `jupyter nbconvert --execute --ExecutePreprocessor.kernel_name=vn30-venv`)

## Open issues / doubts
- Sector map in PLAN.md Phase 3 needs rebuilding against the real VN30 list
  (`data/raw/vn30_symbols.json`) — it currently assumes BCM/PNJ/POW (not
  constituents) and is missing BSR/LPB/VPL (real constituents). Already
  flagged in phase_00_env.md; repeating here since Phase 3 is where it bites.
  Likely buckets: LPB → banks; BSR → energy/utilities; VPL (Vinpearl) →
  new "hospitality/Vingroup-linked" bucket or lumped with VHM/VIC/VRE.
- VPL has only 286 rows (listed 2025-05-13) — very short history; pooled model
  should handle it fine per PLAN.md's stance, but it will contribute almost no
  signal and its early feature windows (needing 252-day warm-up) will drop
  most/all of its rows in Phase 3. Worth a specific note when reporting Phase 3
  row counts so a near-empty VPL contribution isn't mistaken for a bug.
- Did not verify whether the vnstock "first-call bonus" ceiling (~3,003
  trading days) is a hard, permanent limit or could change with library
  updates — if this notebook is ever re-run from scratch, spot-check the
  ticker row counts against this memory file's numbers before trusting a
  silent re-download.

## Next step
- Phase 2, `notebooks/02_eda.ipynb`, cell 1 (per-ticker return stats table),
  using `data/raw/prices_daily.parquet` as the source (no further downloads
  needed — everything is cached).
