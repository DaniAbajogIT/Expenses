from google.auth.transport.requests import AuthorizedSession, Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

from getApplicationPath import getApplicationPath


sheetScope = "https://www.googleapis.com/auth/spreadsheets.readonly"
driveScope = "https://www.googleapis.com/auth/drive.metadata.readonly"
configPath = getApplicationPath()


def authorizeGoogle():
    clientPath = configPath / "client.json"
    tokenPath = configPath / "token.json"
    if not clientPath.is_file():
        raise FileNotFoundError(f"Google authorization file not found: {clientPath}")

    scopes = [sheetScope, driveScope]
    credentials = None
    if tokenPath.is_file():
        credentials = Credentials.from_authorized_user_file(str(tokenPath))
    if not credentials or not credentials.has_scopes(scopes):
        flow = InstalledAppFlow.from_client_secrets_file(str(clientPath), scopes)
        credentials = flow.run_local_server(port=0, open_browser=True)
        tokenPath.write_text(credentials.to_json(), encoding="utf-8")
    elif not credentials.valid:
        if not credentials.expired or not credentials.refresh_token:
            raise ValueError("Google authorization is invalid. Delete token.json and authorize again.")
        credentials.refresh(Request())
        tokenPath.write_text(credentials.to_json(), encoding="utf-8")
    return AuthorizedSession(credentials)
