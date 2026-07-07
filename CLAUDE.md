# VN30 Stock Trend Prediction — Project Rules

ML pipeline predicting the **10-trading-day trend** of VN30 (Vietnam) stocks from daily
OHLCV data (`vnstock` library), evaluated with a realistic long-only backtest.
The full phase-by-phase specification is in **`PLAN.md`**. Current progress lives in
**`memory/phase_*.md`**. This file defines HOW to work; PLAN.md defines WHAT to build.

## Session start protocol (MANDATORY)

1. Read `PLAN.md`.
2. Read ALL `memory/phase_*.md` files in order. They are the single source of truth for
   what previous sessions did, decided, and measured.
3. The current phase = the first phase in PLAN.md without a `status: COMPLETED` summary
   in `memory/`. Continue exactly there. Never redo a completed phase; never skip a
   phase's acceptance criteria.

## Notebook workflow (MANDATORY — the core rule of this project)

All analysis and modeling happens in Jupyter notebooks under `notebooks/`, built
**incrementally, ONE cell at a time**, in this loop:

1. **Code** exactly one cell (one logical step — one download, one check, one plot, one fit).
2. **Run** that cell immediately.
3. **Read** the real output: numbers, tables, plots, warnings, errors.
4. **Reason** in a markdown cell right below: What does this result mean? Is it what we
   expected? Does it change anything in the plan?
5. Only then write the next cell — or go BACK and edit an earlier cell if the output
   revealed a problem, then re-run from that point.

Never write multiple unexecuted cells ahead. Never proceed past an output you have not
interpreted. If a result is surprising (class balance far from expectations, prices that
look unadjusted, an AUC that looks too good), STOP and investigate before continuing —
**suspiciously good results almost always mean data leakage**.

## Phase memory protocol (MANDATORY)

- After finishing a phase (all acceptance criteria in PLAN.md met), write
  `memory/phase_XX_<name>.md` following `memory/_TEMPLATE.md`: status, what was done,
  key numeric results, decisions made and WHY, artifacts produced, open issues, next step.
- If a session must stop mid-phase, still write/update the file with `status: IN PROGRESS`
  and exactly where to resume.
- Keep summaries factual and dense — the next session depends on them entirely.

## Plan evolution (the plan is a living document)

`PLAN.md` was written before any data was seen. Reality outranks the plan: if while
working you discover a data problem, a better feature, a cleaner method, or a smarter
way to do a step, **update PLAN.md (and any related .md file) yourself** — do not
blindly follow an outdated plan, and never deviate silently. Rules for changes:

1. **Evidence first.** Change because of something you actually observed in the data or
   a concrete methodological improvement — not speculation about what might work.
2. **Leave a trace at the point of change** so history is never lost:
   `> CHANGED (YYYY-MM-DD, Phase XX): was <old>; now <new>; because <reason>.`
3. **Log the change and reasoning** in the current phase's `memory/phase_XX_*.md` too.
4. **Keep the plan self-consistent**: if a change ripples into later phases (label,
   features, costs, backtest rules), update those sections in the same edit.
5. **Ratchet rule (non-negotiable):** validation and honesty safeguards — no lookahead,
   purge/embargo, realistic costs, leakage tests, no tuning against the test window —
   may be strengthened but NEVER weakened. A plan change that makes results look better
   by loosening validation is not an improvement; it is the failure mode this rule exists
   to prevent.
6. **User-level decisions** (target definition, horizon, universe, long-only, cost
   assumptions): propose the change with reasoning and confirm with the user
   (AskUserQuestion) before applying — as was done for the Phase 1 subprocess
   workaround. Everything below that level, change autonomously.

## Environment

- Use the project venv for everything: `.venv/bin/python`, `.venv/bin/pip`, `.venv/bin/jupyter`.
- KNOWN ISSUE: system Python lacks venv support. Before Phase 0 the USER must run
  `sudo apt install python3.12-venv` themselves (suggest they type
  `! sudo apt install python3.12-venv` in the session).
- `vnstock` may show a one-time terms/consent prompt on first import — if so, ask the
  user to run the first import interactively.
- After a successful install, freeze exact versions to `requirements.txt`.

## Data science discipline (hard rules)

- **No lookahead**: every feature at time t uses only data ≤ t. The label
  (`fwd_ret_10`) is the ONLY forward-looking column and is built once, explicitly.
- **Chronological evaluation only**: purged walk-forward as specified in PLAN.md,
  with a 10-trading-day embargo. Never randomly shuffle across time.
- **Cache everything**: all downloads go to `data/raw/*.parquet`; never re-download when
  a cache file exists (support a `force=` override). Sleep ~1s between API calls.
- **Seed everything** (`numpy`, LightGBM `random_state`) for reproducibility.
- **Honest reporting**: a realistic AUC here is ~0.52–0.58. Never "fix" a weak result by
  weakening validation. A negative result, properly validated, is a valid outcome.

## Vietnam market constants (use everywhere)

| Constant | Value |
|---|---|
| Commission | 0.15% per side |
| Sell tax | 0.10% (sell side only) |
| Assumed slippage | 0.10% per side |
| Settlement | T+2.5 → minimum hold ≈ 3 trading days |
| Short selling | Not available → **long-only** |
| HOSE daily price limit | ±7% (limit days may be unfillable) |
| Label | `y = 1 if adj_close[t+10]/adj_close[t] − 1 ≥ +3%` |

## Layout

```
CLAUDE.md            # this file — working rules
PLAN.md              # full phase-by-phase specification
memory/              # phase summaries (session-to-session state) + _TEMPLATE.md
utils.py             # shared helpers imported by notebooks (grow it as phases need)
requirements.txt     # frozen after Phase 0
data/raw/            # parquet cache of vnstock downloads (never edit by hand)
data/processed/      # modeling tables, predictions
notebooks/           # 01_data_download … 06_backtest (see PLAN.md)
.venv/               # project virtualenv
```
