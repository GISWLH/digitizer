"""Calendar x axes: dates become day numbers for calibration, ISO dates on output.

A daily series calibrated in fractional years must be averaged to months,
losing a factor of ~30 in resolution. Day numbers (proleptic Gregorian
ordinals, date.toordinal) keep one value per day and are linear in time, so
the ordinary affine axis fit applies unchanged.
"""
from datetime import date, datetime
import re

MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
_DAY_MONTH = re.compile(r"^(\d{1,2})[\s\-/.]?([A-Za-z]{3})[a-z]*\.?$")
_MONTH_DAY = re.compile(r"^([A-Za-z]{3})[a-z]*\.?[\s\-/.]?(\d{1,2})$")


def day_number(text, year=None):
    """Day number of a tick value.

    Accepts YYYY-MM-DD (or /), YYYY-DDD (day of year), and with `year` a bare
    day of year (decimal allowed: 91.5 is noon of 1 April in a common year) or
    a day-month label such as 15-Apr, Apr 15, 15Apr.
    """
    s = str(text).strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d"):
        try:
            return float(datetime.strptime(s, fmt).date().toordinal())
        except ValueError:
            pass
    m = re.fullmatch(r"(\d{4})-(\d{3})", s)
    if m:
        return float(date(int(m[1]), 1, 1).toordinal() + int(m[2]) - 1)
    for rx, d_i, m_i in ((_DAY_MONTH, 1, 2), (_MONTH_DAY, 2, 1)):
        m = rx.match(s)
        if m and m[m_i].lower() in MONTHS:
            if year is None:
                raise ValueError(f"{s!r} needs a year (--date YYYY-MM-DD).")
            return float(date(int(year), MONTHS[m[m_i].lower()], int(m[d_i])).toordinal())
    try:
        doy = float(s)
    except ValueError:
        raise ValueError(f"Cannot read {s!r} as a date: use YYYY-MM-DD, YYYY-DDD or day of year.") from None
    if year is None:
        raise ValueError(f"Day of year {s!r} needs a year (--date YYYY-MM-DD).")
    return date(int(year), 1, 1).toordinal() + doy - 1


def iso_day(number):
    """Nearest calendar day of a day number, as YYYY-MM-DD."""
    return date.fromordinal(int(round(number))).isoformat()


def day_of_year(number):
    d = date.fromordinal(int(round(number)))
    return d.timetuple().tm_yday


def period_count(first, last, unit):
    """Inclusive number of days, months or years between two snapped keys."""
    if unit == "day":
        return int(round(last)) - int(round(first)) + 1
    if unit == "month":
        (y0, m0), (y1, m1) = (map(int, first.split("-")), map(int, last.split("-")))
        return (y1 - y0) * 12 + m1 - m0 + 1
    if unit == "year":
        return int(last) - int(first) + 1
    raise ValueError("unit must be day, month or year")

