"""Pakistani tax year helpers. Tax year N runs from 1 July (N-1) to 30 June N."""
from datetime import date

from .config import get_settings


def current_tax_year(today: date | None = None) -> int:
    today = today or date.today()
    return today.year + 1 if today.month >= 7 else today.year


def tax_year_period(year: int) -> tuple[date, date]:
    return date(year - 1, 7, 1), date(year, 6, 30)


def tax_year_label(year: int) -> str:
    return f"Tax Year {year} (1 Jul {year - 1} - 30 Jun {year})"


def allowed_tax_years() -> list[int]:
    """From the configured first supported year up to next year."""
    start = get_settings().min_tax_year
    end = max(current_tax_year() + 1, start)
    return list(range(start, end + 1))
