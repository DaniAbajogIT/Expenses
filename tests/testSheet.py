from tests.testSupport import prepareSourcePaths

prepareSourcePaths()

import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import requests

import authorizeGoogle
import readSheet
from getSheetInfo import getSheetInfo
from parseSheetId import parseSheetId
from resolveShortcut import resolveShortcut


class TestSheet(unittest.TestCase):
    def testParseSheetId(self):
        self.assertEqual(parseSheetId("abc_123"), "abc_123")
        self.assertEqual(parseSheetId("https://docs.google.com/spreadsheets/d/abc_123/edit?gid=1"), "abc_123")
        for value in ("", "https://example.com/spreadsheets/d/abc", "http://docs.google.com/spreadsheets/d/abc"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parseSheetId(value)

    def testReadSheetUsesReadonlyScope(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            (path / "client.json").write_text("{}", encoding="utf-8")
            credentials = Mock(valid=True)
            credentials.to_json.return_value = "{}"
            flow = Mock()
            flow.run_local_server.return_value = credentials
            response = Mock()
            response.json.return_value = {"values": [["Fecha", "Importe"], ["01/01/2026", "-5,00 €"]]}
            session = Mock()
            session.get.return_value = response
            with (patch.object(authorizeGoogle, "configPath", path),
                  patch.object(authorizeGoogle.InstalledAppFlow, "from_client_secrets_file", return_value=flow) as createFlow,
                  patch.object(authorizeGoogle, "AuthorizedSession", return_value=session)):
                rows = readSheet.readSheet("abc_123", "BANCO!B2:ZZ")
            createFlow.assert_called_once_with(str(path / "client.json"), [authorizeGoogle.sheetScope, authorizeGoogle.driveScope])
            self.assertEqual(rows[1], ["01/01/2026", "-5,00 €"])
            self.assertEqual(session.get.call_args.args[0], "https://sheets.googleapis.com/v4/spreadsheets/abc_123/values/BANCO%21B2%3AZZ")
            response.raise_for_status.assert_called_once()
            session.close.assert_called_once()
            self.assertTrue((path / "token.json").is_file())

    def testReportMissingCredentials(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(authorizeGoogle, "configPath", Path(folder)):
            with self.assertRaises(FileNotFoundError):
                readSheet.readSheet("abc_123", "BANCO!B2:ZZ")

    def testReadSelectedTabFromLink(self):
        metadata = Mock()
        metadata.json.return_value = {"sheets": [{"properties": {"sheetId": 20, "title": "Banco"}}]}
        values = Mock()
        values.json.return_value = {"values": [["Fecha"], ["01/01/2026"]]}
        session = Mock()
        session.get.side_effect = [metadata, values]
        with patch.object(readSheet, "authorizeGoogle", return_value=session):
            rows = readSheet.readSheet("https://docs.google.com/spreadsheets/d/abc_123/edit#gid=20", "")
        self.assertEqual(rows[1], ["01/01/2026"])
        self.assertTrue(session.get.call_args.args[0].endswith("%27Banco%27%21A1%3AZZ"))
        session.close.assert_called_once()

    def testReauthorizeAdditionalScope(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            (path / "client.json").write_text("{}", encoding="utf-8")
            (path / "token.json").write_text("{}", encoding="utf-8")
            oldCredentials = Mock()
            oldCredentials.has_scopes.return_value = False
            credentials = Mock()
            credentials.to_json.return_value = "{}"
            flow = Mock()
            flow.run_local_server.return_value = credentials
            with (patch.object(authorizeGoogle, "configPath", path),
                  patch.object(authorizeGoogle.Credentials, "from_authorized_user_file", return_value=oldCredentials),
                  patch.object(authorizeGoogle.InstalledAppFlow, "from_client_secrets_file", return_value=flow),
                  patch.object(authorizeGoogle, "AuthorizedSession", return_value=Mock())):
                authorizeGoogle.authorizeGoogle()
            flow.run_local_server.assert_called_once()

    def testReportHttpErrors(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            (path / "client.json").write_text("{}", encoding="utf-8")
            (path / "token.json").write_text("{}", encoding="utf-8")
            response = Mock()
            response.raise_for_status.side_effect = requests.HTTPError("No autorizado")
            session = Mock()
            session.get.return_value = response
            with patch.object(readSheet, "authorizeGoogle", return_value=session):
                with self.assertRaises(requests.HTTPError):
                    readSheet.readSheet("abc_123", "BANCO!B2:ZZ")
            session.close.assert_called_once()

    def testSelectShortcutFile(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Test.gsheet"
            path.write_text('{"url":"https://docs.google.com/spreadsheets/d/abc_123/edit","doc_id":"abc_123"}', encoding="utf-8")
            self.assertEqual(resolveShortcut(path, Mock()), "abc_123")
            path.write_text('{"url":"https://example.com/","doc_id":"abc_123"}', encoding="utf-8")
            with self.assertRaises(ValueError): resolveShortcut(path, Mock())

    def testResolveVirtualDriveShortcut(self):
        path = Path(r"G:\Mi unidad\Carpeta\Dani.gsheet")
        folder = Mock()
        folder.json.return_value = {"files": [{"id": "folder1", "mimeType": "application/vnd.google-apps.folder"}]}
        sheet = Mock()
        sheet.json.return_value = {"files": [{"id": "sheet1", "mimeType": "application/vnd.google-apps.spreadsheet"}]}
        session = Mock()
        session.get.side_effect = [folder, sheet]
        with patch.object(Path, "read_text", side_effect=OSError(22, "Unsupported")):
            self.assertEqual(resolveShortcut(path, session), "sheet1")
        self.assertIn("'root' in parents", session.get.call_args_list[0].kwargs["params"]["q"])
        self.assertIn("'folder1' in parents", session.get.call_args_list[1].kwargs["params"]["q"])

    def testRejectAmbiguousShortcut(self):
        session = Mock()
        response = Mock()
        response.json.return_value = {"files": [{"id": "a", "mimeType": "application/vnd.google-apps.spreadsheet"},
                                                 {"id": "b", "mimeType": "application/vnd.google-apps.spreadsheet"}]}
        session.get.return_value = response
        with patch.object(Path, "read_text", side_effect=OSError(22, "Unsupported")):
            with self.assertRaisesRegex(ValueError, "uniquely"):
                resolveShortcut(Path(r"G:\Mi unidad\Dani.gsheet"), session)

    def testOpenSelectedSheet(self):
        session = Mock()
        response = Mock()
        response.json.return_value = {"sheets": [{"properties": {"title": "BANCO"}}]}
        session.get.return_value = response
        with (patch("getSheetInfo.authorizeGoogle", return_value=session),
              patch("getSheetInfo.resolveShortcut", return_value="abc_123")):
            self.assertEqual(getSheetInfo("Dani.gsheet"), ("abc_123", ["BANCO"]))
        session.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
