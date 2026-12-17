"""Period bucketing shared by denominators, time-series builders and monitors."""

from datetime import date, timedelta


def period_start(d: date, granularity: str) -> date:
    """Start of the period containing ``d``. Weeks start on Monday (ISO)."""
    if granularity == 'week':
        return d - timedelta(days=d.weekday())
    if granularity == 'month':
        return d.replace(day=1)
    if granularity == 'quarter':
        return d.replace(month=3 * ((d.month - 1) // 3) + 1, day=1)
    raise ValueError(f'unknown granularity {granularity!r}')
