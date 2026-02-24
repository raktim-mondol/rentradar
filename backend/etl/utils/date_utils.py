"""
Date and time utilities for ETL pipeline.

Provides functions for parsing Australian dates, handling financial quarters,
and generating period identifiers for time-series data.
"""
import logging
from datetime import date, datetime, timedelta
from typing import Optional, Tuple

from dateutil import parser as date_parser
from dateutil.relativedelta import relativedelta

logger = logging.getLogger(__name__)

# Australian states and their timezone abbreviations for date parsing
AUSTRALIAN_STATES = {
    "NSW": "Australia/Sydney",
    "VIC": "Australia/Melbourne",
    "QLD": "Australia/Brisbane",
    "WA": "Australia/Perth",
    "SA": "Australia/Adelaide",
    "TAS": "Australia/Hobart",
    "ACT": "Australia/Canberra",
    "NT": "Australia/Darwin",
}

# Australian date format patterns
AU_DATE_FORMATS = [
    "%d/%m/%Y",  # 25/12/2024
    "%d-%m-%Y",  # 25-12-2024
    "%d %b %Y",  # 25 Dec 2024
    "%d %B %Y",  # 25 December 2024
    "%Y-%m-%d",  # 2024-12-25 (ISO)
    "%d/%m/%y",  # 25/12/24
    "%d-%m-%y",  # 25-12-24
]


def parse_australian_date(
    date_str: str,
    day_first: bool = True,
    year_first: bool = False,
    default_timezone: str = "Australia/Sydney",
) -> Optional[datetime]:
    """
    Parse an Australian date string to datetime.

    Handles various Australian date formats and attempts to detect
    the correct format automatically.

    Args:
        date_str: Date string to parse
        day_first: Whether to assume day comes first in ambiguous dates
        year_first: Whether to assume year comes first in ambiguous dates
        default_timezone: Default timezone if none detected

    Returns:
        Parsed datetime or None if parsing fails
    """
    if not date_str:
        return None

    date_str = date_str.strip()

    # Try parsing with dateutil first (most flexible)
    try:
        dt = date_parser.parse(
            date_str,
            dayfirst=day_first,
            yearfirst=year_first,
        )
        return dt
    except (ValueError, OverflowError) as e:
        logger.debug(f"dateutil parsing failed for '{date_str}': {e}")

    # Try specific Australian formats
    for fmt in AU_DATE_FORMATS:
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            continue

    logger.warning(f"Failed to parse date string: '{date_str}'")
    return None


def get_current_quarter(as_date: bool = False) -> Tuple[int, int]:
    """
    Get the current financial quarter and year.

    Australian financial quarters:
    - Q1: July - September
    - Q2: October - December
    - Q3: January - March
    - Q4: April - June

    Args:
        as_date: If True, returns the start date of the quarter

    Returns:
        Tuple of (quarter, financial_year)
    """
    today = date.today()

    # Australian financial year starts in July
    if today.month >= 7:
        financial_year = today.year
        quarter = (today.month - 7) // 3 + 1
    else:
        financial_year = today.year - 1
        quarter = (today.month + 5) // 3 + 1

    if as_date:
        # Calculate start of quarter
        quarter_start_month = {1: 7, 2: 10, 3: 1, 4: 4}[quarter]
        if quarter == 1:
            quarter_start = date(financial_year, quarter_start_month, 1)
        else:
            quarter_start_year = financial_year if quarter != 3 else financial_year + 1
            quarter_start = date(quarter_start_year, quarter_start_month, 1)
        return quarter_start

    return quarter, financial_year


def get_quarter_start(quarter: int, year: int) -> date:
    """
    Get the start date of a specific financial quarter.

    Args:
        quarter: Quarter number (1-4)
        year: Financial year

    Returns:
        Start date of the quarter
    """
    quarter_months = {1: 7, 2: 10, 3: 1, 4: 4}

    month = quarter_months.get(quarter, 7)

    # Adjust year for Q3 and Q4 (they fall in the next calendar year)
    if quarter in (3, 4):
        year += 1

    return date(year, month, 1)


def get_quarter_end(quarter: int, year: int) -> date:
    """
    Get the end date of a specific financial quarter.

    Args:
        quarter: Quarter number (1-4)
        year: Financial year

    Returns:
        End date of the quarter
    """
    start = get_quarter_start(quarter, year)
    # Add 3 months and subtract 1 day
    return start + relativedelta(months=3) - timedelta(days=1)


def get_period_identifier(
    period_type: str = "month",
    offset: int = 0,
    reference_date: Optional[date] = None,
) -> str:
    """
    Get a period identifier for time-series data.

    Args:
        period_type: Type of period ('month', 'quarter', 'year')
        offset: Number of periods to offset (negative for past)
        reference_date: Reference date (defaults to today)

    Returns:
        Period identifier string (e.g., "2024-01", "2024-Q1", "2024")
    """
    ref_date = reference_date or date.today()

    if period_type == "month":
        target_date = ref_date + relativedelta(months=offset)
        return target_date.strftime("%Y-%m")

    elif period_type == "quarter":
        target_date = ref_date + relativedelta(months=offset * 3)
        quarter, fy = get_current_quarter()

        # Adjust quarter based on offset
        target_quarter = quarter + offset
        target_fy = fy

        while target_quarter < 1:
            target_quarter += 4
            target_fy -= 1
        while target_quarter > 4:
            target_quarter -= 4
            target_fy += 1

        return f"{target_fy}-Q{target_quarter}"

    elif period_type == "year":
        target_date = ref_date + relativedelta(years=offset)
        return str(target_date.year)

    else:
        raise ValueError(f"Invalid period_type: {period_type}")


def get_financial_year(date_value: Optional[date] = None) -> int:
    """
    Get the Australian financial year for a given date.

    Args:
        date_value: Date to get financial year for (defaults to today)

    Returns:
        Financial year
    """
    dt = date_value or date.today()

    # Financial year starts in July
    if dt.month >= 7:
        return dt.year
    else:
        return dt.year - 1


def parse_period_identifier(
    period_id: str,
) -> Tuple[str, int, Optional[int]]:
    """
    Parse a period identifier string into components.

    Args:
        period_id: Period identifier (e.g., "2024-01", "2024-Q1", "2024")

    Returns:
        Tuple of (period_type, year, period_value)
        where period_value is month number, quarter, or None for yearly
    """
    period_id = period_id.strip().upper()

    # Try quarterly format: 2024-Q1
    if "-Q" in period_id:
        parts = period_id.split("-Q")
        year = int(parts[0])
        quarter = int(parts[1])
        return "quarter", year, quarter

    # Try monthly format: 2024-01 or 2024-12
    if "-" in period_id and len(period_id) == 7:
        parts = period_id.split("-")
        year = int(parts[0])
        month = int(parts[1])
        return "month", year, month

    # Try yearly format: 2024
    if period_id.isdigit() and len(period_id) == 4:
        year = int(period_id)
        return "year", year, None

    raise ValueError(f"Invalid period identifier: {period_id}")


def get_date_range_for_period(
    period_type: str,
    year: int,
    period_value: Optional[int] = None,
) -> Tuple[date, date]:
    """
    Get the start and end dates for a period.

    Args:
        period_type: Type of period ('month', 'quarter', 'year')
        year: Year
        period_value: Month number (1-12) or quarter (1-4)

    Returns:
        Tuple of (start_date, end_date)
    """
    if period_type == "month":
        if not period_value or not 1 <= period_value <= 12:
            raise ValueError(f"Invalid month: {period_value}")
        start = date(year, period_value, 1)
        end = start + relativedelta(months=1) - timedelta(days=1)
        return start, end

    elif period_type == "quarter":
        if not period_value or not 1 <= period_value <= 4:
            raise ValueError(f"Invalid quarter: {period_value}")
        start = get_quarter_start(period_value, year)
        end = get_quarter_end(period_value, year)
        return start, end

    elif period_type == "year":
        # Australian financial year: July 1 to June 30
        start = date(year, 7, 1)
        end = date(year + 1, 6, 30)
        return start, end

    else:
        raise ValueError(f"Invalid period_type: {period_type}")


def get_week_start(date_value: Optional[date] = None) -> date:
    """
    Get the start of the week (Monday) for a given date.

    Args:
        date_value: Date to get week start for (defaults to today)

    Returns:
        Start of the week (Monday)
    """
    dt = date_value or date.today()
    return dt - timedelta(days=dt.weekday())


def get_week_end(date_value: Optional[date] = None) -> date:
    """
    Get the end of the week (Sunday) for a given date.

    Args:
        date_value: Date to get week end for (defaults to today)

    Returns:
        End of the week (Sunday)
    """
    dt = date_value or date.today()
    return dt + timedelta(days=6 - dt.weekday())


def get_month_start(date_value: Optional[date] = None) -> date:
    """
    Get the start of the month for a given date.

    Args:
        date_value: Date to get month start for (defaults to today)

    Returns:
        Start of the month
    """
    dt = date_value or date.today()
    return date(dt.year, dt.month, 1)


def get_month_end(date_value: Optional[date] = None) -> date:
    """
    Get the end of the month for a given date.

    Args:
        date_value: Date to get month end for (defaults to today)

    Returns:
        End of the month
    """
    dt = date_value or date.today()
    return get_month_start(dt) + relativedelta(months=1) - timedelta(days=1)


def get_last_n_periods(period_type: str, n: int) -> list:
    """
    Get the last n period identifiers.

    Args:
        period_type: Type of period ('month', 'quarter', 'year')
        n: Number of periods to get

    Returns:
        List of period identifiers
    """
    periods = []
    for i in range(n):
        periods.append(get_period_identifier(period_type, offset=-(i + 1)))
    return periods


def is_business_day(date_value: Optional[date] = None) -> bool:
    """
    Check if a date is a business day (Monday-Friday).

    Args:
        date_value: Date to check (defaults to today)

    Returns:
        True if business day, False otherwise
    """
    dt = date_value or date.today()
    return dt.weekday() < 5  # Monday=0, Friday=4


def get_next_business_day(date_value: Optional[date] = None) -> date:
    """
    Get the next business day after a given date.

    Args:
        date_value: Reference date (defaults to today)

    Returns:
        Next business day
    """
    dt = date_value or date.today()
    next_day = dt + timedelta(days=1)

    while not is_business_day(next_day):
        next_day += timedelta(days=1)

    return next_day


def age_in_days(date_value: datetime, reference: Optional[datetime] = None) -> int:
    """
    Calculate the age of a datetime in days.

    Args:
        date_value: Date to calculate age for
        reference: Reference date (defaults to now)

    Returns:
        Age in days
    """
    ref = reference or datetime.now()
    return (ref - date_value).days
