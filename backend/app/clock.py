from datetime import date, datetime
from zoneinfo import ZoneInfo

from .config import get_settings


def today() -> date:
    """Today's date in the app's time zone (overridable in tests)."""
    return datetime.now(ZoneInfo(get_settings().app_timezone)).date()
