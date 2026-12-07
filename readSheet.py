from urllib.parse import quote

from authorizeGoogle import authorizeGoogle
from parseSheetId import parseSheetId
from resolveSheetRange import resolveSheetRange


def readSheet(sheet, cellRange):
    sheetId = parseSheetId(sheet)
    cellRange = cellRange.strip()
    url = f"https://sheets.googleapis.com/v4/spreadsheets/{sheetId}"
    session = authorizeGoogle()
    try:
        if not cellRange:
            response = session.get(url, params={"fields": "sheets(properties(sheetId,title))"}, timeout=30)
            response.raise_for_status()
            cellRange = resolveSheetRange(sheet, response.json())
        response = session.get(f"{url}/values/{quote(cellRange, safe='')}", params={"valueRenderOption": "FORMATTED_VALUE"}, timeout=30)
        response.raise_for_status()
        return response.json().get("values", [])
    finally:
        session.close()
