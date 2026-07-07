# Phase 00 — Environment setup

status: COMPLETED
date: 2026-07-02
notebook: none (terminal phase per PLAN.md)

## What was done
- User installed `python3.12-venv` via system apt (outside this session).
- Created `.venv` in project root; `.venv/bin/python` = Python 3.12.3.
- Installed packages from `requirements.txt` (vnstock, pandas, numpy, pyarrow,
  lightgbm, scikit-learn, scipy, shap, matplotlib, seaborn, jupyter, ipykernel);
  froze exact versions to `requirements.lock.txt` (already present at session start).
- Ran the Phase 0 smoke test in the terminal (not a notebook):
  - `vnstock` has no `__version__` attribute in 4.0.4; confirmed version via
    `importlib.metadata.version("vnstock")` = **4.0.4**.
  - The old `Vnstock().stock(symbol=..., source=...)` API still works but prints a
    loud deprecation banner pushing the new unified `vnstock.api` module (effective
    31/08/2025). Decided to use the new module directly since this is a fresh install.
  - `from vnstock.api.quote import Quote; Quote(symbol="VCB", source="VCI").history(start=, end=, interval="1D")`
    → DataFrame, columns `time, open, high, low, close, volume`, 3,003 rows,
    2014-06-25 → 2026-07-02 (today). Same shape/call works for `symbol="VNINDEX"`.
  - `from vnstock.api.listing import Listing; Listing(source="VCI").symbols_by_group("VN30")`
    → pandas Series of 30 symbols.
- Created `data/raw/`, `data/processed/`, `notebooks/` directories.
- Created `utils.py` skeleton: `PROJECT_ROOT`, `DATA_RAW`, `DATA_PROCESSED`,
  `HORIZON=10`, `LABEL_THRESHOLD=0.03`, `EMBARGO=10`, cost constants
  (`BUY_COST=0.25%`, `SELL_COST=0.35%`), `MIN_HOLD_DAYS=3`, `HOSE_DAILY_LIMIT=0.07`,
  `LIMIT_DAY_THRESHOLD=0.068`.

## Key results (numbers, not adjectives)
- vnstock version: 4.0.4 (pip), working source = **VCI**, via the new **`vnstock.api`**
  module (`Quote`, `Listing`), NOT the deprecated `Vnstock().stock()` class.
- VCB history: 3,003 rows, 2014-06-25 → 2026-07-02. Columns: time, open, high, low,
  close, volume. (≥ 2,000-row acceptance criterion met.)
- VNINDEX history: same shape/columns, 3,003 rows, same date range — confirms the
  index quote call shape needed in Phase 1.
- VN30 constituent list: exactly 30 symbols (acceptance criterion met):
  ACB, BID, BSR, CTG, FPT, GAS, GVR, HDB, HPG, LPB, MBB, MSN, MWG, PLX, SAB, SHB,
  SSB, SSI, STB, TCB, TPB, VCB, VHM, VIB, VIC, VJC, VNM, VPB, VPL, VRE.

## Decisions made and WHY
- Used the new unified `vnstock.api.quote.Quote` / `vnstock.api.listing.Listing`
  classes instead of the documented-from-memory `Vnstock().stock()` shape in
  PLAN.md, because the installed 4.0.4 actively deprecates the old class (banner
  says it's unsupported as of 31/08/2025) — future-proofing against removal.
  PLAN.md's Phase 1 cells should use these call shapes, not the old ones.
- Did not need to try source="KBS" — VCI worked on the first attempt for both
  quote history and listing.

## Artifacts produced
- `utils.py` (constants only so far).
- `data/raw/`, `data/processed/`, `notebooks/` (empty, created).
- `requirements.txt`, `requirements.lock.txt` (already existed at session start,
  left unchanged — versions confirmed still installed and working).

## Open issues / doubts
- **VN30 sector map drift**: PLAN.md's hand-written sector map (Phase 3) assumes
  BCM, PNJ, POW are constituents — they are NOT in the actual current fetched list.
  The actual list instead contains BSR (oil refining), LPB (bank), VPL (Vinpearl —
  hospitality/Vingroup) which PLAN.md's map doesn't cover. Phase 3 must rebuild the
  sector map against this real list, not copy PLAN.md's version verbatim. Likely
  buckets: LPB → banks; BSR → energy/utilities; VPL → "other" or new
  "real estate/hospitality" bucket (Vingroup-linked, like VHM/VIC/VRE).
- Have not yet confirmed adjusted vs. unadjusted prices — that's Phase 1 cell 6,
  explicitly deferred per PLAN.md.

## Next step
- Start Phase 1, `notebooks/01_data_download.ipynb`, cell-by-cell per PLAN.md,
  using the `vnstock.api.quote.Quote` / `vnstock.api.listing.Listing` call shapes
  recorded above (not the deprecated `Vnstock().stock()` shape written in PLAN.md).
