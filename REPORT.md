# VN30 10-Day Trend Prediction — Report & Go/No-Go

## Verdict, up front

**Conditional no-go for real capital. Qualified go for continued paper-trading / shadow
tracking only**, with a required design change (position sizing) before any capital
decision is revisited. The model has a real, statistically significant ranking signal —
it clearly beats blind stock selection and a passive index benchmark — but the one
concrete strategy tested does not yet beat a trivial "own the whole index" benchmark on a
risk-adjusted basis, and essentially all of its apparent edge came from a single calendar
year that fully reversed in the following six months. That is not evidence of "no
signal"; it is evidence that the signal is real but too weak and regime-dependent, in its
current v1 packaging, to risk money on yet.

## Data & method

- **Universe:** all 30 current VN30 constituents, pooled into one model (ticker/sector as
  categorical features). Daily OHLCV from `vnstock` (v4.0.4, VCI source), 2014-06 → 2026-07,
  74,916 rows after cleaning (VHM's 972 rows of pre-IPO placeholder data dropped). Prices
  confirmed dividend/split-adjusted (near-zero >7.5% single-day moves on known heavy payers).
- **Label:** `y = 1 if adj_close[t+10]/adj_close[t] − 1 ≥ +3%` (10 trading days ahead).
  Overall positive rate 31.4%, stable 20–44% across all years and tickers — no rebalancing
  of the threshold was needed.
- **Features (49 columns, `dataset.parquet` = 67,056 rows):** momentum/returns, volatility
  (realized vol, ATR), oscillators (RSI, MACD, Bollinger %B), trend/location vs moving
  averages, volume/liquidity (Amihud illiquidity, OBV slope), market context (VNINDEX/VN30
  returns, breadth, rolling beta), cross-sectional rank features, calendar, ticker/sector
  categoricals. All features use only data ≤ t; a truncation test proved no lookahead.
- **Validation:** purged walk-forward, 24 monthly folds over the final 24 months
  (2024-07→2026-06), expanding training window, **11-trading-day embargo** (10-day label
  horizon + 1-day gap). All tuning done on data strictly before the test window. A
  20-repeat shuffled-label test confirmed no leakage (mean AUC 0.497, dead-centered on 0.5).
- **Model:** LightGBM classifier (`num_leaves=15, min_child_samples=200,
  feature_fraction=0.8`), selected over logistic regression, an untuned LightGBM, and an
  LGBMRegressor variant on rank IC.

## Results — model vs. baselines (Phase 4/5, pooled over 24 OOS months)

| model | AUC | rank IC (t-stat) | precision@5 |
|---|---|---|---|
| constant (base rate) | 0.50 (by construction) | n/a | 0.256 |
| momentum (`ret_20`) | 0.522 | 0.008 (t=0.6, n.s.) | 0.358 |
| momentum (`mom_12_1`) | 0.515 | 0.028 (t=1.9, borderline) | 0.353 |
| logistic regression | 0.576 | 0.014 (t=0.95, n.s.) | **0.369** |
| **LightGBM (tuned, chosen)** | 0.572 | **0.038 (t=2.63, significant)** | 0.349 |

LightGBM is the only model in the project to reach a statistically significant rank IC on
this test window — the metric that actually matters for a top-k ranking strategy — even
though its AUC and precision@5 are roughly tied with, or slightly behind, plain logistic
regression. This is the honest bar: a modest, real ranking edge, not a large one.

## Results — backtest vs. benchmarks (Phase 6, same 24-month window, full VN costs)

| metric | Strategy (top-5, 10d rebal) | VN-Index B&H | Equal-weight-30 B&H |
|---|---|---|---|
| Total return | 73.95% | 46.32% | 75.02% |
| Annualized vol | 27.67% | 19.32% | 20.37% |
| Sharpe (rf=0) | 1.17 | 1.11 | **1.52** |
| Max drawdown | **−24.3%** | −18.1% | −16.6% |
| Beats random-5 (200 seeds) | **98.5%** (bar: ~90%) | — | — |
| Total cost drag | 11.06 pp | — | — |

**Per-year breakdown — where the edge actually lives** (strategy return minus
equal-weight-30's, same year): 2024 H2 ≈ flat (−3.4pp); **2025 (full year): +37.8pp**;
**2026 H1: −17.6pp** (a full reversal). Two independent computations — Phase 4/5's monthly
rank-IC statistics and Phase 6's full daily P&L simulation — agree that March 2026 was a
materially bad regime for this model, which is reassuring for data integrity but confirms
the edge is not all-weather.

## Limitations

- **Survivorship bias:** the universe is *current* VN30 constituents' full history, not
  the constituents that were actually in the index at each historical date. Accepted as a
  known limitation at project start; not yet corrected.
- **OHLCV-only:** no fundamentals, order flow, or foreign buy/sell data — plausibly the
  single biggest source of unused, orthogonal information (see extensions below).
- **Single OOS regime:** the 24-month walk-forward test window is dominated by one broad
  bull market (VNINDEX +46% over the window); the strategy has never been evaluated
  out-of-sample through a genuine bear regime (2018/2020/2022 crises are in the *training*
  data only). 2026 H1's reversal is the closest thing to a stress test seen so far, and it
  was enough to erase a year of edge.
- **Concentration risk:** the model persistently favors the highest-volatility names
  (GVR alone in 65% of rebalances) because the label rewards absolute, not directional,
  moves — this is a structural property of the label definition, not a bug, but it is why
  the strategy's realized vol/drawdown are worse than a diversified benchmark's.
- **Backtest v1 is unhedged and unsized:** no volatility targeting, no drawdown control,
  fixed top-5 equal weight regardless of conviction spread.

## Why "conditional no-go, not no-go"

The signal survives the two hardest, least forgiving tests in the project: it beats blind
random stock-picking by a wide margin (98.5th percentile) and it beats the passive index
on both return and (barely) Sharpe. It fails only the *hardest* test — beating a
zero-cost, zero-effort "hold everything" basket — and it fails that test by a small,
regime-concentrated margin, not a large or persistent one. That is a genuinely
intermediate result: not strong enough to trade real money on a single 2-year backtest,
but not a dead end either. Phase 6's own sensitivity checks (not adopted, but reported)
show that simply holding a wider basket (top-8 instead of top-5) already closes most of
the gap on every risk-adjusted metric without changing the model at all — the fastest,
lowest-risk next step is a design fix, not a new modeling effort.

## Phase-2 priorities (evidence-based, not doing all at once)

0. **(Free, before any Phase-2 data work) Re-run the backtest with a wider/vol-aware
   book** (top-8, and/or explicit volatility targeting) as the actual v1.1 candidate
   strategy, using the *existing* predictions — no new data or modeling needed, and
   Phase 6 already showed directional evidence this closes the risk-adjusted gap.
1. **Volatility-scaled label / multi-horizon (5-day) experiment.** Phase 6's 5-day
   rebalance sensitivity check showed a large in-sample improvement (Sharpe 1.53 vs 1.17)
   using the same 10-day-horizon predictions resliced — intriguing but explicitly
   unvalidated. Re-running Phase 4/5's walk-forward validation with a genuine 5-day label
   and embargo is the honest way to test whether this is real.
2. **Foreign buy/sell flow / order-flow features.** Likely the single highest-value-add
   extension in the original plan — genuinely new information, not a re-derivation of
   what OHLCV already encodes (unlike most of the current feature set, which is
   technical/momentum-based).
3. **Historical VN30 membership** to remove survivorship bias — important for the
   credibility of any go decision on a longer horizon, though less likely to move the
   headline performance numbers than (1) or (2).
4. **Deep sequence models** — now formally eligible (LightGBM shows a real edge), but
   lowest priority: the dataset is small (~67k rows) for a deep model, and the core
   problem (a modest, regime-dependent edge) is unlikely to be fixed by model architecture
   alone.
5. **`07_daily_picks.ipynb`** — deferred until a clear "go," per PLAN.md. If the user
   wants to proceed with paper trading now despite the "conditional" verdict above, this
   should ship with the wider/vol-aware book from item 0, not the unmodified top-5 v1.
