from dateutil import parser as dateutil, tz
from datetime import datetime
import logging

### Date Handling
tzinfos = {
    "EST": tz.gettz("America/New_York"),
    "EDT": tz.gettz("America/New_York"),
    "CST": tz.gettz("America/Chicago"),
    "CDT": tz.gettz("America/Chicago"),
    "MST": tz.gettz("America/Denver"),
    "MDT": tz.gettz("America/Denver"),
    "PST": tz.gettz("America/Los_Angeles"),
    "PDT": tz.gettz("America/Los_Angeles"),
}


def convert_date(date: str):
    """
    Convert an iso date or a date that looks like: 3/15/2025 8:00 PM PDT
    Returns None if the date string is invalid or cannot be parsed.
    """
    if not date:
        return None
    
    try:
        return datetime.fromisoformat(date.replace("Z", "+00:00"))
    except ValueError:
        try:
            return dateutil.parse(date, tzinfos=tzinfos)
        except (ValueError, TypeError) as e:
            logging.warning(f"Could not parse date string '{date}': {e}")
            return None
