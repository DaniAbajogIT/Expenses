from urllib.parse import parse_qs, urlparse


def resolveSheetRange(sheet, metadata):
    url = urlparse(sheet.strip())
    query = parse_qs(url.query)
    fragment = parse_qs(url.fragment)
    gid = (fragment.get("gid") or query.get("gid") or [None])[0]
    if gid is not None and not gid.isdecimal():
        raise ValueError("The tab ID in the link is invalid.")
    sheets = [item["properties"] for item in metadata.get("sheets", []) if "properties" in item]
    if gid is None and sheets: selected = sheets[0]
    else: selected = next((item for item in sheets if str(item.get("sheetId")) == gid), None)
    if not selected or not selected.get("title"):
        raise ValueError("The tab specified in the link was not found.")
    title = selected["title"].replace("'", "''")
    return f"'{title}'!A1:ZZ"
