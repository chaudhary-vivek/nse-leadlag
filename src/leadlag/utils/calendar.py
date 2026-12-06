"""NSE trading calendar utilities backed by pandas_market_calendars."""

from __future__ import annotations

from datetime import date
from functools import lru_cache

import pandas as pd
import pandas_market_calendars as mcal

# Build once and cache; covers the full project horizon with headroom.
_SCHEDULE_START = "2014-01-01"
_SCHEDULE_END = "2027-12-31"


@lru_cache(maxsize=1)
def _trading_index() -> pd.DatetimeIndex:
    nse = mcal.get_calendar("NSE")
    schedule = nse.schedule(start_date=_SCHEDULE_START, end_date=_SCHEDULE_END)
    return mcal.date_range(schedule, frequency="1D").normalize().tz_localize(None)


def trading_days(start: date, end: date) -> list[date]:
    """Return all NSE trading days in [start, end], inclusive."""
    idx = _trading_index()
    mask = (idx >= pd.Timestamp(start)) & (idx <= pd.Timestamp(end))
    return [ts.date() for ts in idx[mask]]


def is_trading_day(d: date) -> bool:
    return pd.Timestamp(d) in _trading_index()


def prev_trading_day(d: date) -> date:
    idx = _trading_index()
    earlier = idx[idx < pd.Timestamp(d)]
    if earlier.empty:
        raise ValueError(f"No trading day before {d} in calendar range")
    return earlier[-1].date()


def next_trading_day(d: date) -> date:
    idx = _trading_index()
    later = idx[idx > pd.Timestamp(d)]
    if later.empty:
        raise ValueError(f"No trading day after {d} in calendar range")
    return later[0].date()


def n_trading_days_between(start: date, end: date) -> int:
    """Count trading days strictly between start and end (exclusive on both ends)."""
    return len(trading_days(start, end)) - (
        (1 if is_trading_day(start) else 0) + (1 if is_trading_day(end) else 0)
    )
