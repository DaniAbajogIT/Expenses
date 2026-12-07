import errno
import json
from pathlib import Path

from parseSheetId import parseSheetId


def resolveShortcut(path, session):
    path = Path(path)
    if path.suffix.casefold() != ".gsheet":
        raise ValueError("Select a .gsheet shortcut.")
    try:
        contents = path.read_text(encoding="utf-8-sig")
    except OSError as error:
        if error.errno != errno.EINVAL: raise
        return resolveDriveShortcut(path, session)
    data = json.loads(contents)
    if not isinstance(data, dict): raise ValueError("The Google Sheets shortcut is invalid.")
    url = data.get("url")
    identifier = data.get("doc_id")
    if not isinstance(url, str) or not url:
        if not isinstance(identifier, str) or not identifier:
            raise ValueError("The shortcut does not contain a sheet ID.")
        return parseSheetId(identifier)
    sheetId = parseSheetId(url)
    if identifier and identifier != sheetId:
        raise ValueError("The shortcut link and ID do not match.")
    return sheetId


def resolveDriveShortcut(path, session):
    parts = path.parts
    if len(parts) < 3 or parts[1].casefold() not in ("mi unidad", "my drive"):
        raise ValueError("Only shortcuts in Google Drive My Drive can be resolved.")
    parent = "root"
    for folder in parts[2:-1]:
        matches = findDriveItems(session, parent, folder)
        matches = [item for item in matches if item["mimeType"] == "application/vnd.google-apps.folder"]
        if len(matches) != 1: raise ValueError(f"Could not uniquely identify the folder '{folder}' in Google Drive.")
        parent = matches[0]["id"]
    matches = findDriveItems(session, parent, path.stem)
    matches = [item for item in matches if item["mimeType"] == "application/vnd.google-apps.spreadsheet"
               or (item["mimeType"] == "application/vnd.google-apps.shortcut"
                   and item.get("shortcutDetails", {}).get("targetMimeType") == "application/vnd.google-apps.spreadsheet")]
    if len(matches) != 1: raise ValueError(f"Could not uniquely identify the sheet '{path.stem}' in Google Drive.")
    item = matches[0]
    identifier = item.get("shortcutDetails", {}).get("targetId") if item["mimeType"] == "application/vnd.google-apps.shortcut" else item["id"]
    if not identifier: raise ValueError("The Google Drive shortcut has no destination sheet.")
    return parseSheetId(identifier)


def findDriveItems(session, parent, name):
    escaped = name.replace("\\", "\\\\").replace("'", "\\'")
    query = f"'{parent}' in parents and name = '{escaped}' and trashed = false"
    params = {"q": query, "fields": "nextPageToken,files(id,mimeType,shortcutDetails(targetId,targetMimeType))", "pageSize": 1000}
    items = []
    while True:
        response = session.get("https://www.googleapis.com/drive/v3/files", params=params, timeout=30)
        response.raise_for_status()
        data = response.json()
        items.extend(data.get("files", []))
        token = data.get("nextPageToken")
        if not token: return items
        params["pageToken"] = token
