"""Shared constants and helpers for the VN30 trend-prediction project.

Grown incrementally: functions are prototyped in a notebook first, then
promoted here once they're stable (see CLAUDE.md).
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.metrics import roc_auc_score, average_precision_score

# --- Paths -------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent
DATA_RAW = PROJECT_ROOT / "data" / "raw"
DATA_PROCESSED = PROJECT_ROOT / "data" / "processed"

# --- Modeling constants (PLAN.md) --------------------------------------
HORIZON = 10          # trading days ahead for the label
LABEL_THRESHOLD = 0.03  # fwd_ret_10 >= 3% -> y = 1
EMBARGO = 10           # trading-day embargo between train and test in walk-forward

# --- Vietnam market constants (CLAUDE.md) -------------------------------
COMMISSION_PER_SIDE = 0.0015   # 0.15%
SELL_TAX = 0.0010              # 0.10%, sell side only
SLIPPAGE_PER_SIDE = 0.0010     # 0.10% assumed
BUY_COST = COMMISSION_PER_SIDE + SLIPPAGE_PER_SIDE                 # 0.25%
SELL_COST = COMMISSION_PER_SIDE + SLIPPAGE_PER_SIDE + SELL_TAX     # 0.35%
MIN_HOLD_DAYS = 3               # T+2.5 settlement
HOSE_DAILY_LIMIT = 0.07         # +/-7% price limit
LIMIT_DAY_THRESHOLD = 0.068     # |ret_1| >= 6.8% treated as a limit-day artifact/fill risk

# --- Sector map ----------------------------------------------------------
# Validated in Phase 2 EDA against the ACTUAL fetched VN30 list
# (data/raw/vn30_symbols.json, 30/30 tickers assigned) — NOT PLAN.md's
# hand-written map, which is stale (assumes BCM/PNJ/POW, missing BSR/LPB/VPL).
SECTOR_MAP = {
    "ACB": "banks", "BID": "banks", "CTG": "banks", "HDB": "banks",
    "LPB": "banks", "MBB": "banks", "SHB": "banks", "SSB": "banks",
    "STB": "banks", "TCB": "banks", "TPB": "banks", "VCB": "banks",
    "VIB": "banks", "VPB": "banks",
    "VHM": "real_estate", "VIC": "real_estate", "VRE": "real_estate", "VPL": "real_estate",
    "MSN": "consumer", "MWG": "consumer", "SAB": "consumer", "VNM": "consumer",
    "HPG": "materials", "GVR": "materials",
    "GAS": "energy", "PLX": "energy", "BSR": "energy",
    "FPT": "tech",
    "SSI": "securities",
    "VJC": "aviation",
}

# --- Purged walk-forward validation framework (Phase 4) -----------------
# Built and validated cell-by-cell in notebooks/04_baselines.ipynb, promoted here
# once proven correct (embargo/overlap/coverage checks) so Phase 5 reuses it verbatim.


def purged_walk_forward_folds(df, date_col="date", n_test_months=24, embargo_trading_days=11):
    """Expanding-window, purged walk-forward folds, one per calendar month.

    Returns a list of dicts with boolean train/test masks aligned to df's index, plus
    the fold's month label and the exact dates used for the train cutoff / test window
    (for auditing). embargo_trading_days counts TRADING days on the observed calendar
    (built from df's own sorted unique dates), not calendar days.

    PLAN.md's embargo is 10 (label horizon) + 1 (gap) = 11 trading days — deliberately
    NOT read from EMBARGO (=10) above, to avoid silently reintroducing that off-by-one.
    """
    dates = df[date_col]
    calendar = np.sort(dates.unique())
    cal_index = pd.Series(np.arange(len(calendar)), index=pd.PeriodIndex(pd.to_datetime(calendar), freq="M"))
    months = cal_index.index
    unique_months = months.unique().sort_values()
    test_months = unique_months[-n_test_months:]

    folds = []
    for m in test_months:
        month_dates = calendar[months == m]
        test_start, test_end = month_dates.min(), month_dates.max()
        first_day_idx = np.searchsorted(calendar, test_start)
        cutoff_idx = first_day_idx - embargo_trading_days
        if cutoff_idx < 0:
            continue  # not enough history before this month for the embargo
        train_cutoff = calendar[cutoff_idx]
        train_mask = (dates <= train_cutoff).to_numpy()
        test_mask = ((dates >= test_start) & (dates <= test_end)).to_numpy()
        folds.append({
            "month": str(m),
            "train_mask": train_mask,
            "test_mask": test_mask,
            "train_cutoff": train_cutoff,
            "test_start": test_start,
            "test_end": test_end,
        })
    return folds


def rank_ic_by_date(dates, scores, fwd_ret):
    """Per-date Spearman corr(scores, fwd_ret) across tickers. Returns a Series indexed by date."""
    tmp = pd.DataFrame({"date": dates.to_numpy(), "score": np.asarray(scores), "fwd_ret": np.asarray(fwd_ret)})

    def _corr(g):
        if len(g) < 3 or g["score"].nunique() < 2:
            return np.nan
        return stats.spearmanr(g["score"], g["fwd_ret"]).statistic

    return tmp.groupby("date").apply(_corr, include_groups=False)


def precision_at_k_by_date(dates, scores, y, k=5):
    """Per-date precision@k: share of the top-k scores that day with y=1. Returns a Series indexed by date."""
    tmp = pd.DataFrame({"date": dates.to_numpy(), "score": np.asarray(scores), "y": np.asarray(y)})

    def _prec(g):
        top = g.nlargest(min(k, len(g)), "score")
        return top["y"].mean()

    return tmp.groupby("date").apply(_prec, include_groups=False)


def compute_metrics(dates, scores, y, fwd_ret, k=5):
    """Core metric bundle: AUC, average precision, rank IC (mean + t-stat), precision@k."""
    scores = np.asarray(scores)
    y = np.asarray(y)
    auc = roc_auc_score(y, scores) if len(np.unique(y)) > 1 else np.nan
    ap = average_precision_score(y, scores)
    ic_series = rank_ic_by_date(dates, scores, fwd_ret)
    ic_series = ic_series.dropna()
    ic_mean = ic_series.mean()
    ic_tstat = ic_mean / (ic_series.std(ddof=1) / np.sqrt(len(ic_series))) if len(ic_series) > 1 else np.nan
    prec_series = precision_at_k_by_date(dates, scores, y, k=k).dropna()
    prec_mean = prec_series.mean()
    return {
        "auc": auc, "avg_precision": ap,
        "rank_ic_mean": ic_mean, "rank_ic_tstat": ic_tstat, "rank_ic_n_dates": len(ic_series),
        f"precision_at_{k}": prec_mean,
    }


def evaluate_walk_forward(df, folds, score_fn, date_col="date", y_col="y", fwd_ret_col="fwd_ret_10", k=5):
    """Run score_fn(train_df, test_df) -> 1D array of scores over every fold.

    Returns:
      per_fold_df    - one row per fold with that fold's metrics
      pooled_metrics - metrics computed on all test rows across all folds pooled together
      pooled_test    - the concatenated test rows with a 'score' column attached
    """
    per_fold_rows = []
    all_test = []
    for f in folds:
        train_df = df.loc[f["train_mask"]]
        test_df = df.loc[f["test_mask"]].copy()
        test_df["score"] = np.asarray(score_fn(train_df, test_df))
        m = compute_metrics(test_df[date_col], test_df["score"], test_df[y_col], test_df[fwd_ret_col], k=k)
        m["month"] = f["month"]
        m["n_test"] = len(test_df)
        per_fold_rows.append(m)
        all_test.append(test_df)

    per_fold_df = pd.DataFrame(per_fold_rows).set_index("month")
    pooled_test = pd.concat(all_test, ignore_index=True)
    pooled_metrics = compute_metrics(
        pooled_test[date_col], pooled_test["score"], pooled_test[y_col], pooled_test[fwd_ret_col], k=k
    )
    return per_fold_df, pooled_metrics, pooled_test
