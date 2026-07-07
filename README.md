# VN30 10-Day Trend Prediction

ML pipeline predicting whether each VN30 (Vietnam) stock will rise **≥ +3% over the
next 10 trading days**, ranked cross-sectionally and evaluated with a realistic
long-only backtest (Vietnamese trading costs, T+2.5 settlement, no shorting).

**Research project — not financial advice, not a live trading system.** See the
verdict below before drawing any conclusions about real-money use.

## Verdict

**Conditional no-go for real capital. Qualified go for paper-trading only.**

The model has a real, statistically significant ranking signal — it clearly beats
blind stock selection (98.5th percentile vs. 200 random-5 draws) and beats the VN-Index
buy-and-hold benchmark. But it does **not** yet beat a trivial "own the whole index"
(equal-weight-30) benchmark on a risk-adjusted basis, and essentially all of its
apparent edge over that benchmark came from a single calendar year (2025) that fully
reversed in the following six months (2026 H1). The signal is real but too weak and
regime-dependent, in its current v1 packaging, to risk money on yet.

Full reasoning, tables, and limitations: **[`REPORT.md`](REPORT.md)**.
For what the model actually predicts, how you'd use it, and observed win rates
month-by-month: **[`USAGE_AND_WINRATE.md`](USAGE_AND_WINRATE.md)**.

## Key results

| model | AUC (pooled, 24 OOS months) | rank IC (t-stat) | precision@5 |
|---|---|---|---|
| constant (base rate) | 0.50 | n/a | 0.256 |
| momentum (`ret_20`) | 0.522 | 0.008 (n.s.) | 0.358 |
| logistic regression | 0.576 | 0.014 (n.s.) | 0.369 |
| **LightGBM (tuned, chosen)** | 0.572 | **0.038 (t=2.63, sig.)** | 0.349 |

| backtest metric (2024-07 → 2026-06, full VN costs) | Strategy (top-5) | VN-Index B&H | Equal-weight-30 B&H |
|---|---|---|---|
| Total return | 73.95% | 46.32% | 75.02% |
| Sharpe (rf=0) | 1.17 | 1.11 | **1.52** |
| Max drawdown | −24.3% | −18.1% | −16.6% |
| Beats random-5 (200 seeds) | **98.5%** | — | — |

## Project layout

```
CLAUDE.md              # working rules (session protocol, notebook workflow, discipline)
PLAN.md                # full phase-by-phase specification (living document)
REPORT.md              # final report: results, limitations, go/no-go verdict
USAGE_AND_WINRATE.md   # what the model predicts, how to trade it, monthly win rates
memory/                # phase-by-phase progress log (phase_00 .. phase_07)
utils.py               # shared helpers (constants, sector map, walk-forward + metrics framework)
requirements.txt        # pinned dependencies
notebooks/
  01_data_download.ipynb    # vnstock fetch, adjustment/quality checks, caching
  02_eda.ipynb               # return stats, regimes, liquidity, label preview, signal check
  03_features_labels.ipynb   # labels + 49 features, leakage/truncation tests
  04_baselines.ipynb         # purged walk-forward framework + 3 baselines
  05_lightgbm.ipynb          # LightGBM model, tuning, shuffled-label leakage test, SHAP
  06_backtest.ipynb          # long-only top-k backtest vs. benchmarks, sensitivity
data/
  raw/                # cached vnstock downloads (OHLCV per ticker + indices)
  processed/           # dataset.parquet (modeling table), predictions.parquet (OOS scores)
```

## Method summary

- **Universe:** all 30 current VN30 constituents, one pooled LightGBM model
  (ticker/sector as categoricals).
- **Label:** `y = 1 if adj_close[t+10]/adj_close[t] − 1 ≥ +3%`.
- **Validation:** purged walk-forward, 24 monthly folds over the final 24 months,
  expanding window, 11-trading-day embargo (10-day label horizon + 1-day gap). All
  tuning done on data strictly before the test window. Leakage checked via a
  20-repeat shuffled-label test (mean AUC 0.497).
- **Backtest:** rebalance every 10 trading days, top-5 by predicted probability,
  equal-weight, execution at close of t+1, realistic commission/tax/slippage
  (0.25% buy / 0.35% sell), limit-day fill risk modeled.

## Reproducing

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/jupyter nbconvert --execute --inplace notebooks/01_data_download.ipynb
# ... 02 through 06 in order; each depends on the previous notebook's output in data/
```

All raw/processed data needed to reproduce Phases 2–7 without re-downloading is
already committed under `data/`.

## Next steps (evidence-based priority)

0. Re-backtest with a wider/vol-aware book (top-8, volatility targeting) using
   existing predictions — free, no new data needed.
1. Validate a genuine 5-day-horizon label/embargo (current 5-day-rebalance
   sensitivity check looks good but is unvalidated).
2. Foreign buy/sell flow features (likely the highest-value new information source).
3. Historical VN30 membership (remove survivorship bias).
4. Deep sequence models (lowest priority — dataset is small, problem is regime-
   dependence, not architecture).
