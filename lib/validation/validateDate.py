import re
from datetime import date


def validateDate(text):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        raise ValueError("The date must use YYYY-MM-DD format.")
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        raise ValueError("The date is invalid.") from None
