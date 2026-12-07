import re
from urllib.parse import urlparse


def parseSheetId(value):
    value = value.strip()
    if re.fullmatch(r"[a-zA-Z0-9_-]+", value): return value
    url = urlparse(value)
    if url.scheme != "https" or url.hostname != "docs.google.com":
        raise ValueError("Enter a valid Google Sheets link or sheet ID.")
    match = re.fullmatch(r"/spreadsheets/d/([a-zA-Z0-9_-]+)(?:/.*)?", url.path)
    if not match: raise ValueError("Enter a valid Google Sheets link or sheet ID.")
    return match.group(1)
