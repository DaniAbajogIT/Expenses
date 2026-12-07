from authorizeGoogle import authorizeGoogle
from resolveShortcut import resolveShortcut


def getSheetInfo(path):
    session = authorizeGoogle()
    try:
        sheetId = resolveShortcut(path, session)
        response = session.get(
            f"https://sheets.googleapis.com/v4/spreadsheets/{sheetId}",
            params={"fields": "sheets(properties(sheetId,title))"}, timeout=30,
        )
        response.raise_for_status()
        sheets = [item["properties"]["title"] for item in response.json().get("sheets", []) if "properties" in item]
        if not sheets: raise ValueError("The sheet has no available tabs.")
        return sheetId, sheets
    finally:
        session.close()
