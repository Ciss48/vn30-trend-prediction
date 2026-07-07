# PLAN — VN30 10-Day Trend Prediction

> Read `CLAUDE.md` first: cell-by-cell notebook workflow and the `memory/phase_*.md`
> protocol are mandatory. Work through phases strictly in order. Each phase ends with
> acceptance criteria and a memory summary.

## 0. Goal and locked-in design decisions

Predict, for every VN30 stock every trading day, whether it will be **worth buying over
the next 10 trading days (~2 calendar weeks)**, then trade the top-ranked names long-only.
"Research first, trade later": all evaluation must survive realistic Vietnamese trading
frictions before any real money is considered.

These decisions were made deliberately (with the user). They are strong defaults, not
dogma: this whole plan is a **living document** — follow the "Plan evolution" rules in
`CLAUDE.md` to change anything here when the data justifies it (leave a `> CHANGED` trace,
log it in the phase memory, keep later phases consistent, never weaken validation).
The five decisions below are user-level: propose + confirm with the user before changing.

1. **Universe = ALL current VN30 constituents, one pooled model** (ticker/sector as
   categorical features). More data (~30 tickers × ~2,500 days ≈ 75k rows) beats
   hand-picking. Cross-sector influence enters as *features* (market/sector context,
   cross-sectional ranks), not as extra targets. Known accepted limitation: using
   current constituents' full history = mild survivorship bias (phase-2 fix if needed).
2. **Target** (primary, binary classification):
   ```
   fwd_ret_10 = adj_close[t+10] / adj_close[t] − 1     # 10 TRADING days ahead
   y = 1 if fwd_ret_10 ≥ +0.03 else 0
   ```
   +3% clears the ~0.5–0.6% realistic round-trip cost with real margin, so a positive
   prediction is directly tradable. Keep raw `fwd_ret_10` as an auxiliary column — the
   trading strategy is **cross-sectional ranking** (buy top-k by predicted probability),
   and rank quality is measured with rank IC as well as AUC.
3. **Primary model = LightGBM** on engineered tabular features. Baselines must be beaten
   first. Deep models (LSTM/Transformer) are phase-2 ONLY if LightGBM shows an edge.
4. **Horizon = 10 trading days**, evaluation embargo = 10 trading days everywhere.
5. **Long-only** (no retail shorting in VN), min hold 3 trading days (T+2.5).

Expectation setting: realistic out-of-sample AUC is **0.52–0.58**; rank IC of 0.02–0.05
is already interesting. The edge, if any, comes from ranking + cost control, not accuracy.

---

## Phase 0 — Environment setup (terminal, no notebook)

**Prerequisite (user action):** system lacks `python3.12-venv`. Ask the user to run:
`! sudo apt install python3.12-venv`

**Steps**
1. `python3 -m venv .venv` in the project root; upgrade pip.
2. `.venv/bin/pip install vnstock pandas numpy pyarrow lightgbm scikit-learn matplotlib shap jupyter ipykernel`
   - vnstock latest is **v4.0.0 (2026-04-28)**; v3.4.0+ added the KBS data source.
     Pin whatever installs cleanly; record the exact version in the phase memory.
3. **Smoke test** (small throwaway script or `python -c`, still terminal):
   - Import vnstock, print `vnstock.__version__`.
   - v3-style API (v4 may differ — check `help()` / the README on GitHub if it errors):
     ```python
     from vnstock import Vnstock
     stock = Vnstock().stock(symbol="VCB", source="VCI")   # try "KBS" if VCI fails
     df = stock.quote.history(start="2015-01-01", end=<today>, interval="1D")
     vn30 = stock.listing.symbols_by_group("VN30")
     ```
   - Confirm: VCB history has ≥ 2,000 rows with columns like time/open/high/low/close/volume;
     VN30 list has 30 symbols.
   - Note: first import may require accepting terms interactively — hand to the user if so.
4. `pip freeze > requirements.txt` (or write the key pinned packages manually).
5. Create `utils.py` skeleton: `DATA_RAW`, `DATA_PROCESSED` path constants; cost constants
   from CLAUDE.md; `HORIZON = 10`; `LABEL_THRESHOLD = 0.03`. Functions get added in later
   phases as notebooks need them (write in notebook first, promote to utils.py once stable).

**Acceptance criteria:** venv runs; smoke test passes (VN30 list = 30 symbols, VCB ≥ 2,000
rows); requirements.txt written; exact vnstock version + working source (VCI/KBS) + exact
API call shape recorded in `memory/phase_00_env.md`.

---

## Phase 1 — Notebook `01_data_download.ipynb`

Objective: all raw data cached locally so no later phase ever touches the network.

**Cell-by-cell outline** (each numbered item ≈ one code cell + one reasoning cell):
1. Imports, constants (`START = "2015-01-01"`, `END = today`), paths from `utils.py`.
2. Fetch VN30 constituent list → print it. Reason: does it look right (~13 banks is
   normal — VN30 is bank-heavy)? Save to `data/raw/vn30_symbols.json` **with fetch date**.
3. Download loop, one ticker at a time: skip if `data/raw/{ticker}.parquet` exists;
   else fetch daily OHLCV, basic-validate (rows > 0, no negative prices), save, sleep ~1s.
   Print a per-ticker summary table (rows, first date, last date).
   Reason: tickers with short history (listed after 2015, e.g. newer banks) are KEPT —
   the pooled model handles unequal history.
4. Same for indices: `VNINDEX` and `VN30` (index symbols via the same quote API) →
   `data/raw/index_{name}.parquet`.
5. Load everything back; build one long dataframe `(date, ticker, open, high, low, close,
   volume)`; report shape and per-ticker date coverage.
6. **Adjustment check (critical):** if prices are NOT dividend/split-adjusted, every
   later indicator is broken. Test: HOSE limits daily moves to ±7%, so any
   `|close-to-close return| > 7.5%` is an adjustment artifact (ex-dividend/split gap),
   not a real move. Count such days per ticker.
   - A handful across 10 years on known dividend payers (VNM, FPT, HPG) → prices are
     likely UNADJUSTED → try the other vnstock source/price type that returns adjusted
     prices; if none exists, STOP and record the problem in memory (decision needed).
   - Zero/near-zero such days → prices are adjusted → proceed.
7. Missing-session check: compare each ticker's dates against VNINDEX's trading calendar;
   report gaps and zero-volume days (suspensions).
8. Save combined `data/raw/prices_daily.parquet` (+ indices merged or separate columns).

**Acceptance criteria:** 30 tickers cached; indices cached; adjustment verdict reached
and justified with numbers; quality table (gaps, zero-volume) produced; combined parquet
saved. Memory file: `memory/phase_01_data.md` (include adjustment verdict + the counts).

---

## Phase 2 — Notebook `02_eda.ipynb`

Objective: understand the data and pre-validate the label. Every question below = one
code cell + one reasoning cell.

1. Per-ticker return stats table (mean, std, skew, min, max of daily returns).
2. Limit-day analysis: days with |return| ≥ 6.8% per ticker per year. Reason about
   fill risk for the backtest.
3. Volume: rolling median volume per ticker; zero-volume/suspension days; liquidity
   ranking (matters for real trading later).
4. Daily-return correlation matrix across the 30 tickers (heatmap, ordered by sector) —
   do sectors cluster? (Justifies sector features.)
5. Market regimes: VNINDEX with drawdown shading — mark 2018 correction, COVID-03/2020,
   2022 bear (≈ −35%), recovery. Reason: the test window must contain more than one regime
   if possible.
6. **Label preview** (temporary computation, real one comes in Phase 3):
   distribution of `fwd_ret_10`; positive rate of `y` overall, per year, per ticker.
   - Expected ballpark: 25–40% positives. If a year shows < 15% or > 55%, note it —
     the threshold may need the volatility-scaled variant (see Phase 3 note).
7. Signal existence sanity check: Spearman corr between `ret_20` (past 20d return) and
   `fwd_ret_10` per day, averaged (a crude momentum IC). Reason: is there ANY
   cross-sectional signal? Even ±0.02 average matters. Also check the sign — Vietnamese
   retail-heavy markets sometimes show short-term REVERSAL instead of momentum; if IC is
   negative that is still exploitable information, not an error — record it.
8. Findings summary markdown cell at the end.

**Acceptance criteria:** all 7 questions answered with numbers + reasoning; label balance
table recorded in `memory/phase_02_eda.md`; explicit note on momentum vs reversal finding.

---

## Phase 3 — Notebook `03_features_labels.ipynb`

Objective: `data/processed/dataset.parquet` — one row per (date, ticker), all features
strictly from data ≤ t, label from t+10.

**Labels** (build FIRST, in one explicit cell):
- `fwd_ret_10 = adj_close.shift(-10) / adj_close − 1` (groupby ticker; TRADING days via shift, not calendar).
- `y = (fwd_ret_10 >= 0.03).astype(int)`.
- Variant column (compute now, decide later): `y_vol = (fwd_ret_10 >= 0.75 * roll_std20 * sqrt(10))`
  where `roll_std20` = 20d std of daily returns. Only used if Phase 2 showed unstable balance.

**Features** (each block = one cell + result check; shift discipline: everything uses ≤ t):
- *Momentum/returns:* `ret_1, ret_2, ret_3, ret_5, ret_10, ret_20, ret_60`
  (pct change of adj_close over k days); `mom_12_1 = close[t−21]/close[t−252] − 1`.
- *Volatility:* `vol_10, vol_20` = std of daily returns over window; `atr_14 / close`
  (ATR = mean of true range, Wilder smoothing acceptable).
- *Oscillators:* `rsi_14` (Wilder); `macd_hist` = (EMA12 − EMA26 − signal EMA9) / close;
  `bb_pctb` = (close − MA20) / (2 × std20).
- *Trend/location:* `close/MA20 − 1`, `close/MA50 − 1`, `close/MA200 − 1`;
  `close / rolling_252_max − 1` (dist from 52w high); `close / rolling_252_min − 1`.
- *Volume:* `vol_z20` = (volume − MA20(volume)) / std20(volume); OBV 20d slope / close;
  `illiq_20` = mean(|ret_1| / (volume × close)) (Amihud, optional).
- *Limit days:* count of |ret_1| ≥ 6.8% in past 20d.
- *Market context (merge by date):* VNINDEX `ret_1, ret_5, ret_20, vol_20`; VN30 same;
  breadth = share of the 30 tickers above their MA20; `beta_60` = rolling cov(stock, index)/var(index).
- *Cross-sectional (per date, across tickers):* percentile rank of `ret_20`; percentile
  rank of `vol_20`; `ret_20 − sector_mean(ret_20)`.
- *Calendar:* day-of-week, month (int categories).
- *Categoricals:* `ticker`, `sector` as pandas `category` dtype (LightGBM handles natively).

**Sector map** (in `utils.SECTOR_MAP`, validated 30/30 against the actual fetched
`data/raw/vn30_symbols.json`): banks (14): ACB BID CTG HDB LPB MBB SHB SSB STB TCB TPB
VCB VIB VPB · real_estate (4): VHM VIC VRE VPL · consumer (4): MSN MWG SAB VNM ·
materials (2): HPG GVR · energy (3): GAS PLX BSR · tech (1): FPT · securities (1): SSI ·
aviation (1): VJC.

> CHANGED (2026-07-02, Phase 3): was the hand-written map above (assumed BCM/PNJ/POW as
> constituents, real estate limited to BCM/VHM/VIC/VRE, energy limited to GAS/PLX/POW,
> no `"other"` bucket needed); now the validated map above; because BCM, PNJ, and POW
> are NOT in the actual current VN30 constituent list (confirmed via `vnstock` in Phase
> 0/1), while BSR, LPB, and VPL ARE constituents and were missing from the hand-written
> version. Discovered in Phase 2 EDA, promoted to `utils.py` and PLAN.md in Phase 3.

**Hygiene + leakage tests (cells):**
1. Drop rows: warm-up NaNs (first ~252 days per ticker) and last 10 days (no label).
   Report rows dropped and final shape (expect roughly 55–70k rows).
2. NaN report per feature (must be ~0 after warm-up drop; investigate any column > 0.1%).
3. **Truncation test:** recompute features using data only up to date D for a sample
   ticker; assert they equal the full-sample features at date D (proves no lookahead).
4. Label audit: assert `fwd_ret_10` at the last labeled date uses only prices ≤ END.
5. Save `data/processed/dataset.parquet`; print final class balance.

**Acceptance criteria:** dataset saved; truncation test passes; class balance in the
expected band (or the y_vol decision recorded); feature list + shape + balance in
`memory/phase_03_features.md`.

---

## Phase 4 — Notebook `04_baselines.ipynb`

Objective: validation framework + honest bars to beat. **The framework here is reused
verbatim in Phase 5 — promote it to `utils.py` once it works.**

**Purged walk-forward specification (exact):**
- Test window = final 24 months of data. Folds = calendar months.
- For test month M: `test = rows with date ∈ M`;
  `train = rows with date ≤ (first trading day of M) − 11 trading days`
  (10-day embargo because labels look 10 days forward + 1 day gap).
- Expanding window (train grows each fold). ~24 folds.
- Any tuning/threshold choices use ONLY data before the test window (pre-2024-ish).

**Baselines (each: one cell fit/score + one cell reasoning):**
1. Constant probability = train positive rate (sanity floor; AUC = 0.5 by construction).
2. Momentum rule: score = `ret_20` (and `mom_12_1` as a second variant); no fitting.
   **If Phase 2 found reversal (negative IC), also score = `−ret_20`.**
3. Logistic regression on all numeric features (standardize; drop ticker or one-hot it).

**Metrics — compute per fold, report pooled + per-fold spread (same function for every
model in this project):**
- AUC, average precision.
- **Rank IC**: per date, Spearman corr(score, `fwd_ret_10`) across tickers; report mean
  and t-stat across dates. This is THE metric that matters for a top-k strategy.
- Precision@5-per-day: of the 5 highest scores each day, share with y = 1.

**Acceptance criteria:** metrics table for all baselines; walk-forward + metric functions
promoted to `utils.py`; numbers recorded in `memory/phase_04_baselines.md`.

---

## Phase 5 — Notebook `05_lightgbm.ipynb`

Objective: the main model, evaluated identically to baselines, plus leakage proof.

1. Starting params (conservative, anti-overfit for noisy financial data):
   `num_leaves=31, min_child_samples=100, learning_rate=0.05, n_estimators=500,
   feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1, random_state=42`.
   Early stopping: last ~10% of each fold's train dates (with a 10-day gap) as val set.
2. Run full walk-forward → metrics table vs baselines. Reason carefully: better/worse,
   per-fold stability, per-year breakdown.
3. Modest tuning ONLY on pre-test-window data (purged CV inside it):
   grid `num_leaves ∈ {15, 31, 63}`, `min_child_samples ∈ {50, 100, 200}`,
   `feature_fraction ∈ {0.6, 0.8, 1.0}`. Pick by rank IC, refit, rerun walk-forward once.
   Do NOT iterate tuning against the test window — that is overfitting the test set.
4. **Leakage test (mandatory):** rerun one representative fold with labels randomly
   shuffled → AUC must land in ~0.48–0.52. If it doesn't, there is leakage — STOP, find it.
   > CHANGED (2026-07-02, Phase 5): was "AUC must land in ~0.48–0.52" judged from a single
   > shuffle; now judged from the MEAN AUC across ≥20 independent label shuffles on the
   > representative fold, which must land close to 0.50; because a single shuffle on one
   > ~600-row test fold (correlated cross-sectionally — ~30 tickers/day share market-wide
   > moves) is too noisy to trust on its own — empirically, 20 shuffles on Phase 5's
   > representative fold ranged 0.399–0.584 (std 0.049) even though genuinely unleaked,
   > and the real (unshuffled) model's fold-level AUCs across the full 24-fold run swing
   > 0.32–0.75 for the same reason. This is a strengthening (harder to fool with a lucky
   > single draw), never a weakening, consistent with CLAUDE.md's ratchet rule.
5. SHAP summary on the last fold's model; reason about the top ~15 features (do they
   make market sense? mostly momentum/vol/market-regime is plausible).
6. Regression variant (LGBMRegressor on `fwd_ret_10`, same folds) — compare rank IC only;
   keep whichever ranks better as "the model".
7. Save walk-forward test predictions: `data/processed/predictions.parquet` with
   `date, ticker, prob (or score), fwd_ret_10, y` — the input for Phase 6.

**Acceptance criteria:** beats baselines on rank IC / AUC out-of-sample OR the shortfall
is honestly documented; shuffled-label test passed; predictions.parquet saved;
`memory/phase_05_model.md` with the full comparison table and chosen config.

---

## Phase 6 — Notebook `06_backtest.ipynb`

Objective: convert predictions into a realistic long-only strategy verdict.

**Strategy rules (v1 — keep exactly these before trying variants):**
- Rebalance every 10 trading days (aligned with the label horizon).
- On rebalance date t: rank tickers by model score from t's prediction;
  select **top 5**, equal-weight.
- Execution at **close of t+1** (signals use close of t → no same-day execution).
  If a selected name moves |ret| ≥ 6.8% on t+1 (limit day), assume NO fill → keep cash.
- Names re-selected consecutively are held (no churn cost).
- Costs: buy 0.25% (commission + slippage); sell 0.35% (commission + slippage + 0.10% tax).

**Cells:**
1. Load predictions; build the rebalance schedule; show a sample of picks.
2. Portfolio simulation loop → daily equity curve. (Keep it simple: track holdings,
   apply costs on trades, use adjusted close-to-close returns.)
3. Benchmarks on the same window: (a) VN-Index buy & hold; (b) random-5 picks, 200 seeds
   → distribution of final returns (the strategy must beat ~90%+ of random draws to be
   interesting); (c) equal-weight all-30 portfolio.
4. Metrics table: total return, CAGR, annualized vol, Sharpe (rf = 0, note it), max
   drawdown, hit rate per rebalance, average turnover, total cost drag (sum of costs paid).
5. Plots: equity curves (strategy vs benchmarks), drawdown chart, histogram of
   per-rebalance strategy returns.
6. Sensitivity cells: top-3 vs top-5 vs top-8; rebalance 5d vs 10d; with/without a
   probability floor (e.g., only trade if prob > train-set 70th percentile). One variant
   per cell with reasoning — do NOT grid-search the backtest (that's overfitting too).
   > CHANGED (2026-07-07, Phase 6): was "train-set 70th percentile"; now the 70th
   > percentile of all `prob` values observed on strictly earlier TEST dates (expanding,
   > past-only window); because Phase 5's per-fold training-set probability distributions
   > were never persisted (they only exist transiently inside that notebook's run), and
   > re-deriving them would mean refitting Phase 5's models — out of scope for a backtest
   > sensitivity check. The substitute preserves the actual no-lookahead invariant (only
   > data strictly before each rebalance date is ever used to set the floor), which is the
   > property PLAN.md's rule actually protects — a strengthening-compatible substitution,
   > not a weakening, per CLAUDE.md's ratchet rule.
7. Honest verdict markdown: does the edge survive costs? Which regime does it come from
   (check per-year)? What breaks it?

**Acceptance criteria:** strategy vs all three benchmarks with full costs; sensitivity
checked without over-optimizing; verdict written; `memory/phase_06_backtest.md` includes
the final metrics table and the verdict sentence.

---

## Phase 7 — Report and go/no-go

1. `REPORT.md` in project root: 1–2 pages — data, method, results tables (baselines vs
   model, backtest vs benchmarks), limitations (survivorship bias, OHLCV-only, single
   market regime risks), and a clear **go / no-go** on paper trading.
2. Decision on phase-2 extensions, in priority order (pick based on results, don't do all):
   - Foreign buy/sell flows + order-flow features from vnstock (likely highest value-add).
   - Volatility-scaled label variant / multi-horizon (5d, 15d).
   - Historical VN30 membership to remove survivorship bias.
   - Deep sequence model comparison (only if LightGBM already shows a real edge).
   - `07_daily_picks.ipynb`: refit on all data monthly, output today's ranked list for
     paper trading (only after a "go").
3. `memory/phase_07_report.md`.

---

## Known traps (read before every phase)

- **Unadjusted prices** silently poison everything → Phase 1 cell 6 is non-negotiable.
- **Overlapping 10-day labels** make naive CV leak → always the 11-trading-day gap.
- **Tuning against the test window** (including backtest variants) = self-deception.
- vnstock API differs between v3/v4 and sources (VCI/KBS/TCBS) — trust the smoke test,
  not documentation from memory; record the working call shapes in phase_00 memory.
- Some VN30 tickers listed after 2015 (short history) — keep, don't drop.
- `groupby(ticker)` before every `shift`/rolling op — cross-ticker contamination
  from a missing groupby is the classic silent bug here.
