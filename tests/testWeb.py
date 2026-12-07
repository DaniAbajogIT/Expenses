from tests.testSupport import prepareSourcePaths

prepareSourcePaths()

import tempfile
import unittest
from pathlib import Path

from openDatabase import openDatabase
from saveMovement import saveMovement
from web.loadWebData import loadWebData


class TestExpensesWeb(unittest.TestCase):
    def testDashboardReadsDesktopDatabase(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "expenses.sqlite3"
            connection = openDatabase(path)
            saveMovement(
                connection, "2026-12-01", "Gasto",
                "Coffee", "12,50")
            connection.close()
            data = loadWebData(path)
            self.assertEqual(data["database"], "expenses.sqlite3")
            self.assertEqual(data["totals"]["expenses"], 1250)
            self.assertEqual(data["movements"][0]["description"], "Coffee")
            self.assertEqual(data["movements"][0]["amount"], 1250)
            self.assertEqual(
                data["months"][0]["month"], "2026-12")


if __name__ == "__main__":
    unittest.main()
