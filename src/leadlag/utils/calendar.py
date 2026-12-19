import datetime

import pandas_market_calendars as mcal

_calendar = mcal.get_calendar("NSE")


def trading_days(start: str, end: str) -> list[datetime.date]:
    """Return all NSE trading days in [start, end], inclusive."""
    schedule = _calendar.schedule(start_date=start, end_date=end)
    # pandas_market_calendars omits New Year's Day for most years
    return [ts.date() for ts in schedule.index if not (ts.month == 1 and ts.day == 1)]
