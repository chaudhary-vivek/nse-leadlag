# CLAUDE.md — NSE Lead-Lag Project

Read this file in full before doing anything in this repo. It describes what the project is, the rules that can't be broken, and how to work with me.

## 1. What this project is

A research project that tests whether yesterday's moves in "leader" NSE stocks predict today's moves in "follower" stocks, and whether that edge survives Indian trading costs.

- **Universe:** about 200 liquid NSE stocks, rebuilt point-in-time every month.
- **Horizon:** daily. The signal is computed after the close on day t, positions are entered at the open on t+1, and they are held to the open on t+2.
- **Output:** a public GitHub repo, a 6–8 page write-up and one chart of P&L after costs. This is a portfolio piece for quant research roles. **Honest methodology matters more than a high Sharpe.** A modest net result that survives scrutiny beats an impressive one that doesn't.
- **Owner:** Vivek, a data scientist with a strong statistics background (time series, hypothesis testing, MCMC, GNNs). I work on this one day a week, on Sundays, about 6 hours each time.

## 2. Non-negotiable rules

Never break these, even if I ask in passing. If a request would break one, say so and stop.

1. **Point-in-time universe.** On each date, only stocks that were in the universe on that date are used. Never use today's constituent list for past dates.
2. **No look-ahead.** A feature dated t uses only data available at the close of day t. Targets start at the open of t+1. Any change to features or targets must keep `tests/test_no_lookahead.py` passing.
3. **Shorts through futures only.** The short side may hold only stocks with single-stock futures on that date (`has_futures == True`). Shorting in the cash market is not allowed.
4. **Walk-forward only.** Every model is fit on a past window and scored on the block after it, with a 2-day gap between them. Nothing is tuned on test data, including hyperparameters, feature choices and thresholds.
5. **Every run is logged.** Each experiment appends one row to `results/experiments.csv`. Never delete or edit past rows: the count of variants tried feeds the deflated Sharpe.
6. **Costs are on by default.** Once `backtest/costs.py` exists, every backtest reports net results. A gross figure only ever appears next to the net one.
7. **Never fabricate data or results.** If a download fails, a file is missing or a number can't be computed, say so. Never fill gaps with synthetic data, made-up figures or "example" outputs presented as real.
8. **Don't edit tests to make them pass.** If a test fails, fix the code or explain why the test is wrong and ask me first.

## 3. Tech stack

- Python 3.11+, with `uv` for the environment (or Poetry if `uv` isn't available). Pin all versions in `pyproject.toml`.
- **Data:** `polars` for the panel and `pyarrow` for Parquet. Use pandas only where a library needs it.
- **Models:** `scikit-learn` (Lasso), `lightgbm` (from Sunday 4 onwards), `statsmodels` (Granger tests, Newey–West errors).
- **Speed:** vectorised NumPy and Polars first; `numba` for backtest loops; `joblib` to run the per-stock fits in parallel.
- **Config:** YAML files in `configs/`, loaded into dataclasses or pydantic. Every experiment is a new config file, not a code edit.
- **Quality:** `pytest`, `ruff` (lint and format), type hints on all public functions.

Do not add a GNN, a transformer or any deep-learning dependency unless I ask for one. The model ladder is deliberate: see section 7.

## 4. Repo structure

```
nse-leadlag/
├── pyproject.toml
├── README.md
├── CLAUDE.md
├── configs/
│   ├── base.yaml             # dates, universe rules, cost model, walk-forward windows
│   └── lasso_baseline.yaml
├── data/                     # gitignored
│   ├── raw/                  # untouched downloads; never modified after download
│   ├── interim/              # cleaned daily OHLCV, one Parquet per year
│   └── processed/            # panel.parquet: date × symbol, features and targets
├── src/leadlag/
│   ├── data/
│   │   ├── download.py       # bhavcopy pulls (cash + F&O) with caching and retries
│   │   ├── universe.py       # point-in-time membership
│   │   ├── adjust.py         # return construction; jump and circuit checks
│   │   └── panel.py          # date × symbol panel
│   ├── features/
│   │   ├── returns.py        # open-to-open, close-to-close, market-residualised
│   │   └── lagged.py         # lagged return matrices
│   ├── graph/
│   │   ├── lasso_graph.py    # graph from nonzero Lasso coefficients
│   │   └── granger.py        # rolling Granger with FDR control (Sunday 3)
│   ├── models/
│   │   ├── baselines.py      # momentum, short-term reversal, sector reversion
│   │   ├── lasso_leadlag.py
│   │   └── lgbm_pooled.py    # Sunday 4+
│   ├── backtest/
│   │   ├── walkforward.py
│   │   ├── portfolio.py      # ranks to weights, long cash / short futures, turnover cap
│   │   ├── costs.py          # STT, brokerage, exchange fees, stamp duty, GST, slippage
│   │   └── metrics.py        # IC, rank IC, Newey–West t-stat, IC decay, Sharpe, deflated Sharpe
│   └── utils/
│       ├── calendar.py       # NSE trading days and holidays
│       └── logging.py        # appends to results/experiments.csv
├── scripts/
│   ├── 01_pull_data.py
│   ├── 02_build_universe.py
│   ├── 03_build_panel.py
│   └── 10_run_walkforward.py # --config configs/<name>.yaml
├── notebooks/                # exploration only; no result may depend on a notebook
├── tests/
│   ├── test_universe.py
│   ├── test_no_lookahead.py
│   └── test_costs.py
├── results/
│   └── experiments.csv
└── paper/
```

## 5. Data specification

### Source
- **NSE daily bhavcopies** for the cash (EQ series) and F&O segments, 2015 to the present. These are the source of record.
- Cache every file in `data/raw/` and never download the same file twice. NSE throttles heavy scraping, so add polite delays, retries with backoff and a browser-like User-Agent. Libraries such as `jugaad-data` may help, but check what they actually return.
- **The bhavcopy format changed around July 2024** (to the UDiFF layout). The parser needs one branch per format, plus a test that a date on each side parses to the same schema. **Verify the exact cut-over date from the files themselves.**
- Don't use yfinance for anything that feeds results: it only lists symbols trading today (survivorship bias).

### Point-in-time universe (`universe.py`)
- On the first trading day of each month, rank EQ-series stocks by **median daily traded value over the previous 126 trading days**. The top 200 form that month's universe.
- Exclude stocks with fewer than 200 trading days of history.
- `has_futures[date, symbol]` is True if the symbol appears in that day's F&O bhavcopy.
- Output: `data/processed/universe.parquet` with columns `date, symbol, in_universe, has_futures, median_traded_value`.

### Returns (`adjust.py`, `features/returns.py`)
- Build returns from ratios inside each day's file, not from raw price levels. The plan assumes `PREVCLOSE` in the bhavcopy is adjusted for splits and bonuses on the ex-date. **Verify this on Sunday 1** by checking a few known splits and bonuses. If it isn't adjusted, stop and tell me.
  - Close-to-close: `CLOSE_t / PREVCLOSE_t − 1`
  - Open-to-open, from the open on t−1 to the open on t: `(OPEN_t / PREVCLOSE_t) × (CLOSE_{t−1} / OPEN_{t−1}) − 1`
- Dividends are not adjusted in v1. Record this as a known limitation in the README.
- Flag, don't drop:
  - any daily return beyond ±30% (for review against corporate actions);
  - days when a stock hit its upper or lower circuit, which must be untradeable in the backtest.

## 6. The Lasso lead-lag baseline (the Sunday 1 model)

For each target stock i, at each walk-forward refit:

- **Target:** the open-to-open return from the open on t+1 to the open on t+2, minus the universe's equal-weighted return over the same period.
- **Features:** close-to-close returns on days t and t−1 for every universe stock, with the equal-weighted market return removed (about 400 features, the stock's own lags included).
- **Scaling:** standardise using training-window statistics only.
- **Missing values:** a stock with no data or outside the universe contributes 0 as a feature and is dropped as a target.
- **Walk-forward:** a 504-day training window, refit every 21 days, test on the next 21 days, with a 2-day gap between train and test.
- **λ selection:** a grid of 20 values, chosen by rank IC on the last 63 days of the training window. Use warm starts along the grid.
- **Saved outputs:**
  - `predictions.parquet` (date, symbol, score)
  - `coefs.parquet` (fit_date, target, leader, lag, coef)
  - one row in `experiments.csv`
- **Metrics:**
  - daily cross-sectional Spearman rank IC, with its mean and Newey–West t-statistic;
  - IC by year;
  - the same model scored against a close-to-close target, labelled "untradeable timing" and used only to measure how much signal is lost overnight.
- **Sanity check:** a realistic mean daily rank IC here is about 0.01–0.03. **If the mean IC is above 0.05, treat it as a likely leak**, and audit the timing before reporting it.

## 7. Roadmap (one phase per gate)

| Sundays | Phase | Gate to pass before moving on |
|---|---|---|
| 1–2 | Data, universe, Lasso IC; momentum, reversal and sector baselines; cost model | Universe and no-look-ahead tests pass |
| 3 | Rolling Granger + FDR graph, compared with the Lasso graph | A stable set of edges across refits |
| 4–5 | Pooled LightGBM (own lags, leader-weighted returns, size, volatility); Lasso + LightGBM blend; a neural model only if LightGBM plateaus | Best model chosen on out-of-sample rank IC |
| 6–7 | Portfolio: long cash, short futures, turnover cap, full cost model; IC decay over 1–5 days; capacity | Net Sharpe and IC decay reported |
| 8 | Regime breaks (drift tests: COVID, the 2024 F&O rule changes); deflated Sharpe over all logged runs | Result holds across regimes, or the failure is explained |
| 9–10 | Paper, README with the net P&L chart, clean-up | Reproducible from a clean clone |

**Current phase: Sunday 1.**

## 8. Sunday 1 checklist

- [x] Scaffold the repo as in section 4, with `pyproject.toml`, ruff, pytest and `.gitignore` (which excludes `data/`).
- [x] `utils/calendar.py`: the NSE trading calendar.
- [x] `download.py`: cash + F&O bhavcopies for 2015 to the present, cached, both formats parsed. Start this early, since it runs in the background.
- [ ] `universe.py` + `tests/test_universe.py`. The tests check: no stock enters before its data exists, exactly 200 names per month after the warm-up, and `has_futures` matches the F&O file.
- [ ] `adjust.py` + `panel.py`: returns, ±30% flags, circuit flags.
- [ ] `notebooks/00_data_sanity.ipynb`: names per day, return distributions, the 20 largest moves listed for a manual check.
- [ ] `lasso_leadlag.py` + `walkforward.py` + `metrics.py`.
- [ ] `tests/test_no_lookahead.py`. Change a future value (for example, the returns at t+1) and assert that every feature at t is unchanged.
- [ ] One full run through `scripts/10_run_walkforward.py --config configs/lasso_baseline.yaml` → row 1 of `experiments.csv`.
- [ ] Five lines of notes in the README: what the IC looked like and what seemed off.

## 9. How to work with me

- **Explain as you go, briefly.** This is a portfolio project and I must be able to defend every line in an interview. For anything non-obvious (a timing choice, a statistical test, a vectorisation trick), add a short comment or a sentence in your reply saying *why*.
- **Plan before big changes.** For anything touching more than about 3 files, or any change to the data pipeline, timing or the cost model, show me the plan first and wait for a go-ahead.
- **Small, reviewable commits.** One logical change per commit, with messages like `data: parse UDiFF bhavcopy format`. Don't push without asking.
- **Run the tests before saying something works.** Report the actual output, including failures. "Should work" isn't good enough.
- **Flag doubts explicitly.** If a data quirk, a surprising number or a methodological shortcut could undermine the result, raise it, even if it slows us down.
- **Prefer simple and correct over clever.** Keep the code readable for a reviewer. Optimise only when a run becomes slow enough to block experiments; the target is a full walk-forward in under about 10 minutes.
- **Track where we stopped.** At the end of a session, update the checklist in section 8 (or the current phase's equivalent) and add a short "Next session starts with…" line at the bottom of this file.

## 10. Open items to verify

- [x] Exact date of the bhavcopy format change, and the column mapping between the old and new layouts.
  Verified 2026-12-06: new UDiFF format (nsearchives) available from 2024-01-02; old format (archives) returns 404 from ~2024-12. Cutover set to 2024-01-01 in `configs/base.yaml`. Column maps documented in `src/leadlag/data/download.py`.
- [ ] That `PREVCLOSE` is adjusted for splits and bonuses on ex-dates (check at least 3 known events).
- [x] How the F&O bhavcopy identifies stock futures versus index futures, so `has_futures` is built correctly.
  Verified: old format uses `INSTRUMENT == "FUTSTK"`; new UDiFF uses `FinInstrmTp == "STF"`. Both normalised to `FUTSTK` in the output schema. See `download.py:_FO_INSTRUMENT_MAP`.
- [ ] The current rates for STT, exchange transaction charges, SEBI fees, stamp duty and GST on cash delivery and stock futures. Look them up from official sources before writing `costs.py`, and record each rate with its source and effective date in `configs/base.yaml`. These rates have changed in recent budgets, so don't use remembered values.

**Flag (calendar accuracy):** `pandas_market_calendars` NSE calendar shows 2025-01-01 as a trading day, but NSE observes New Year's Day. Cross-check the full NSE holiday list before `universe.py` goes live — a wrong holiday moves a month boundary by one day.

---
Next session starts with: Sunday 1, block 2 — `universe.py` + `tests/test_universe.py` + `adjust.py` + `panel.py`. The download is running in the background (PID 97331, `data/download.log`). Check `data/raw/` coverage before building the universe.
