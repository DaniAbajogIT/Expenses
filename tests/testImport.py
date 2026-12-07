from tests.testSupport import prepareSourcePaths

prepareSourcePaths()

import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import date
from pathlib import Path
from unittest.mock import patch

from acceptDuplicates import acceptDuplicates
from detectTable import detectColumns
from getAcceptedDuplicates import getAcceptedDuplicates
import getLastDatabase
import rememberDatabase
from getMovements import getMovements
from findDuplicateGroups import findDuplicateGroups
from importMovements import importMovements
from openDatabase import DEFAULT_CATEGORIES, openDatabase
from openExistingDatabase import openExistingDatabase
from parseBankAmount import parseBankAmount
from parseBankDate import parseBankDate
from parsePastedTable import parsePastedTable
from resolveSheetRange import resolveSheetRange
from saveDatabase import saveDatabase
from upgradeExpenseDatabase import upgradeExpenseDatabase


class TestImport(unittest.TestCase):
    def testReopenWithObsoleteMovementTrigger(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "old-trigger.sqlite3"
            connection = openDatabase(path)
            movementId = connection.execute(
                "INSERT INTO movements (date, type, description, cents) "
                "VALUES ('2026-01-01', 'Gasto', 'Keep', 500)").lastrowid
            projectId = connection.execute("INSERT INTO projects (name) VALUES ('Project')").lastrowid
            connection.execute("INSERT INTO project_movements VALUES (?, ?)", (projectId, movementId))
            connection.execute("DROP TABLE category_budget_periods")
            connection.execute(
                "CREATE TABLE category_budget_periods (id INTEGER PRIMARY KEY, startDate TEXT, endDate TEXT, "
                "CHECK ((startDate IS NULL AND endDate IS NULL) OR "
                "(startDate IS NOT NULL AND endDate IS NOT NULL)))")
            connection.execute("INSERT INTO category_budget_periods VALUES (1, NULL, NULL)")
            connection.execute("DROP TRIGGER delete_movement_relations")
            connection.execute(
                "CREATE TRIGGER delete_movement_relations AFTER DELETE ON movements BEGIN "
                "DELETE FROM project_budget_movements WHERE movementId = OLD.id; "
                "DELETE FROM project_movements WHERE movementId = OLD.id; END")
            connection.commit()
            connection.close()

            with closing(openExistingDatabase(path)) as connection:
                self.assertEqual(connection.execute("SELECT description FROM movements").fetchone(), ("Keep",))
                self.assertEqual(connection.execute("SELECT * FROM project_movements").fetchall(),
                                 [(projectId, movementId)])
                trigger = connection.execute(
                    "SELECT sql FROM sqlite_master WHERE name = 'delete_movement_relations'").fetchone()[0]
                self.assertNotIn("project_budget_movements", trigger)
                connection.execute("DELETE FROM movements WHERE id = ?", (movementId,))
                self.assertEqual(connection.execute("SELECT * FROM project_movements").fetchall(), [])
                connection.commit()
            reopened = openExistingDatabase(path)
            reopened.close()

    def testObsoleteTriggerRepairRollsBackOnMigrationFailure(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "failed-upgrade.sqlite3"
            connection = openDatabase(path)
            connection.execute("DROP TABLE category_budget_periods")
            connection.execute(
                "CREATE TABLE category_budget_periods (id INTEGER PRIMARY KEY, startDate TEXT, endDate TEXT, "
                "CHECK (startDate IS NOT NULL))")
            connection.execute("DROP TRIGGER delete_movement_relations")
            connection.execute(
                "CREATE TRIGGER delete_movement_relations AFTER DELETE ON movements BEGIN "
                "DELETE FROM project_budget_movements WHERE movementId = OLD.id; END")
            connection.commit()
            connection.close()
            with self.assertRaisesRegex(ValueError, "unsupported schema"):
                openExistingDatabase(path)
            with closing(sqlite3.connect(path)) as unchanged:
                trigger = unchanged.execute(
                    "SELECT sql FROM sqlite_master WHERE name = 'delete_movement_relations'").fetchone()[0]
                self.assertIn("project_budget_movements", trigger)
                self.assertNotIn("name", {row[1] for row in unchanged.execute(
                    "PRAGMA table_info(category_budget_periods)")})

    def testLegacyProjectMaterialsAreRejectedWithoutChanges(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "tasks.sqlite3"
            connection = sqlite3.connect(path)
            connection.execute(
                "CREATE TABLE movements "
                "(id INTEGER PRIMARY KEY, date TEXT, type TEXT, "
                "description TEXT, cents INTEGER, "
                "account TEXT DEFAULT '', "
                "duplicateAccepted INTEGER DEFAULT 0)")
            connection.execute(
                "CREATE TABLE projects "
                "(id INTEGER PRIMARY KEY, name TEXT NOT NULL, "
                "estimatedCents INTEGER DEFAULT 0, "
                "status TEXT DEFAULT 'Planned', "
                "progress INTEGER DEFAULT 0, "
                "budgetCreated INTEGER DEFAULT 0, "
                "days INTEGER DEFAULT 1)")
            connection.execute(
                "INSERT INTO projects (id, name, progress) "
                "VALUES (1, 'Roof', 35)")
            connection.execute(
                "CREATE TABLE project_budgets "
                "(id INTEGER PRIMARY KEY, projectId INTEGER NOT NULL, "
                "parentId INTEGER, stage TEXT NOT NULL, "
                "startDate TEXT NOT NULL, days INTEGER NOT NULL, "
                "budgetCents INTEGER NOT NULL, "
                "status TEXT NOT NULL)")
            connection.executemany(
                "INSERT INTO project_budgets VALUES (?, 1, NULL, ?, "
                "'2026-01-01', 1, 0, 'Planned')",
                ((7, "Zulu"), (3, "Alpha")))
            connection.commit()
            connection.close()
            with closing(sqlite3.connect(path)) as original:
                before = list(original.iterdump())
            with self.assertRaisesRegex(ValueError, "Incompatible"):
                openDatabase(path)
            with closing(sqlite3.connect(path)) as unchanged:
                self.assertEqual(list(unchanged.iterdump()), before)

    def testOutdatedProjectSchemaIsRejectedBeforeMovementUpgrade(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "projects.sqlite3"
            connection = sqlite3.connect(path)
            connection.execute(
                "CREATE TABLE movements "
                "(id INTEGER PRIMARY KEY, date TEXT, type TEXT, "
                "description TEXT, cents INTEGER)")
            connection.execute(
                "INSERT INTO movements VALUES "
                "(1, '2026-01-01', 'Gasto', 'Roof materials', 5000)")
            connection.execute(
                "CREATE TABLE projects "
                "(id INTEGER PRIMARY KEY, name TEXT NOT NULL)")
            connection.execute(
                "INSERT INTO projects (name) VALUES ('Project')")
            connection.execute(
                "CREATE TABLE project_budgets "
                "(id INTEGER PRIMARY KEY, parentId INTEGER, stage TEXT NOT NULL, "
                "startDate TEXT NOT NULL, days INTEGER NOT NULL, "
                "budgetCents INTEGER NOT NULL, status TEXT NOT NULL)")
            connection.execute(
                "INSERT INTO project_budgets VALUES "
                "(3, NULL, 'Tiles', '2026-01-01', 10, 30000, 'Planned')")
            connection.execute(
                "CREATE TABLE project_movements "
                "(projectId INTEGER NOT NULL, "
                "movementId INTEGER PRIMARY KEY)")
            connection.execute(
                "INSERT INTO project_movements VALUES (1, 1)")
            connection.execute(
                "CREATE TABLE movement_items "
                "(id INTEGER PRIMARY KEY, movementId INTEGER NOT NULL, "
                "concept TEXT NOT NULL, magnitude TEXT NOT NULL, "
                "unitPriceCents INTEGER NOT NULL, units TEXT NOT NULL, "
                "totalCents INTEGER NOT NULL, projectId INTEGER, "
                "projectBudgetId INTEGER, supplier TEXT NOT NULL DEFAULT '')")
            connection.execute(
                "INSERT INTO movement_items "
                "(movementId, concept, magnitude, unitPriceCents, units, "
                "totalCents, projectId, projectBudgetId, supplier) "
                "VALUES (1, 'Tiles', 'm2', 2500, '2', 5000, 1, 3, 'Shop')")
            connection.commit()
            connection.close()

            with closing(sqlite3.connect(path)) as original:
                before = list(original.iterdump())
            with self.assertRaisesRegex(ValueError, "Incompatible"):
                openExistingDatabase(path)
            with closing(sqlite3.connect(path)) as unchanged:
                self.assertEqual(list(unchanged.iterdump()), before)

    def testLegacyItemSchemaIsRejectedRepeatedly(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "supplier.sqlite3"
            connection = sqlite3.connect(path)
            connection.execute(
                "CREATE TABLE movement_items "
                "(id INTEGER PRIMARY KEY, movementId INTEGER NOT NULL, "
                "concept TEXT NOT NULL, magnitude TEXT NOT NULL, "
                "unitPriceCents INTEGER NOT NULL, units TEXT NOT NULL, "
                "totalCents INTEGER NOT NULL, projectBudgetId INTEGER)")
            connection.commit()
            connection.close()
            with closing(sqlite3.connect(path)) as original:
                before = list(original.iterdump())
            for _ in range(2):
                with self.assertRaisesRegex(ValueError, "Incompatible"):
                    openDatabase(path)
                with closing(sqlite3.connect(path)) as unchanged:
                    self.assertEqual(list(unchanged.iterdump()), before)

    def testIncompatibleSchemasAreRejectedBeforeAnyUpgrade(self):
        schemas = (
            "CREATE TABLE project_budgets (id INTEGER PRIMARY KEY)",
            "CREATE TABLE project_budget_movements (projectBudgetId INTEGER, movementId INTEGER)",
            "CREATE TABLE products (id INTEGER PRIMARY KEY, concept TEXT)",
            "CREATE TABLE suppliers (id INTEGER PRIMARY KEY)",
            "CREATE TABLE project_movements (projectId INTEGER)",
            "CREATE TABLE project_material_movements (materialId INTEGER)",
            "CREATE TABLE tickets (id INTEGER PRIMARY KEY, movementId INTEGER NOT NULL UNIQUE, "
            "name TEXT NOT NULL, supplier TEXT NOT NULL, notes TEXT NOT NULL)",
            "CREATE TABLE tickets (id INTEGER PRIMARY KEY, movementId INTEGER, "
            "name TEXT NOT NULL, supplier TEXT NOT NULL, notes TEXT NOT NULL)",
            "CREATE TABLE tickets (id INTEGER PRIMARY KEY, movementId INTEGER UNIQUE, "
            "name TEXT NOT NULL, supplier TEXT NOT NULL, notes TEXT NOT NULL, projectBudgetId INTEGER)",
            "CREATE TABLE movement_items (id INTEGER PRIMARY KEY, ticketId INTEGER, concept TEXT, "
            "magnitude TEXT, unitPriceCents INTEGER, units TEXT, totalCents INTEGER, "
            "projectId INTEGER, materialId INTEGER, supplier TEXT, productId INTEGER, "
            "projectBudgetId INTEGER)",
            "CREATE TRIGGER update_project_budget_item_insert AFTER INSERT ON movements "
            "BEGIN SELECT 1; END",
            "CREATE TABLE products (id INTEGER PRIMARY KEY, concept TEXT NOT NULL, "
            "magnitude TEXT NOT NULL, unitPriceCents INTEGER NOT NULL, supplier TEXT NOT NULL); "
            "INSERT INTO products VALUES (1, 'Tile', '', 1, ''), (2, ' tile ', '', 2, '')",
        )
        for schema in schemas:
            with self.subTest(schema=schema):
                connection = sqlite3.connect(":memory:")
                self.addCleanup(connection.close)
                connection.executescript(
                    "CREATE TABLE movements (id INTEGER PRIMARY KEY, date TEXT, type TEXT, "
                    "description TEXT, cents INTEGER); "
                    "INSERT INTO movements VALUES (1, '2026-01-01', 'Gasto', 'Keep', 50); "
                    + schema + ";")
                before = list(connection.iterdump())
                with self.assertRaisesRegex(ValueError, "Incompatible"):
                    upgradeExpenseDatabase(connection)
                self.assertEqual(list(connection.iterdump()), before)

    def testModernCatalogDataIsNotMigratedOrRepairedOnReopen(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        connection.execute("INSERT INTO products VALUES (1, ' Tile ', 'm2', 100, 'Shop')")
        connection.execute("INSERT INTO tickets (id, name) VALUES (1, 'Receipt')")
        connection.execute(
            "INSERT INTO movement_items VALUES (1, 1, 'Original', 'm2', 100, '1', "
            "100, NULL, NULL, 'Shop', 1)")
        connection.execute("DROP TRIGGER insert_project_movement")
        connection.execute("INSERT INTO project_movements VALUES (99, 99)")
        connection.commit()
        for _ in range(2):
            upgradeExpenseDatabase(connection)
            self.assertEqual(connection.execute(
                "SELECT concept FROM products").fetchone(), (" Tile ",))
            self.assertEqual(connection.execute(
                "SELECT concept FROM movement_items").fetchone(), ("Original",))
            self.assertEqual(connection.execute(
                "SELECT * FROM project_movements").fetchall(), [(99, 99)])
            self.assertEqual(connection.execute(
                "SELECT COUNT(*) FROM suppliers").fetchone(), (0,))
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute("INSERT INTO project_movements VALUES (98, 98)")

    def testFreshTicketSchemaAllowsUnassignedTicketsButRequiresUniqueMovements(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        movementId = connection.execute(
            "INSERT INTO movements (date, type, description, cents) "
            "VALUES ('2026-01-01', 'Gasto', 'Receipt', 50)").lastrowid
        connection.execute("INSERT INTO tickets (movementId) VALUES (NULL)")
        connection.execute("INSERT INTO tickets (movementId) VALUES (NULL)")
        connection.execute("INSERT INTO tickets (movementId) VALUES (?)", (movementId,))
        with self.assertRaises(sqlite3.IntegrityError):
            connection.execute("INSERT INTO tickets (movementId) VALUES (?)", (movementId,))

    def testLegacyBudgetPeriodsKeepTheirValues(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "legacy.sqlite3"
            connection = sqlite3.connect(path)
            connection.execute(
                "CREATE TABLE category_budget_periods (id INTEGER PRIMARY KEY, startDate TEXT, endDate TEXT, "
                "CHECK ((startDate IS NULL AND endDate IS NULL) OR "
                "(startDate IS NOT NULL AND endDate IS NOT NULL)))")
            connection.execute("CREATE INDEX period_dates ON category_budget_periods (startDate)")
            connection.execute(
                "CREATE TABLE category_budgets (category TEXT, budgetPeriodId INTEGER, cents INTEGER, "
                "PRIMARY KEY(category, budgetPeriodId))")
            connection.execute(
                "INSERT INTO category_budget_periods VALUES (7, '2025-01-01', '2025-12-31')")
            connection.execute("INSERT INTO category_budgets VALUES ('Food', 7, 2500)")
            connection.commit()
            connection.close()
            connection = openDatabase(path)
            self.assertEqual(connection.execute(
                "SELECT startDate, endDate, name FROM category_budget_periods WHERE id = 7").fetchone(),
                ("2025-01-01", "2025-12-31", "Name1"))
            self.assertEqual(connection.execute(
                "SELECT autoEnd FROM category_budget_periods WHERE id = 7").fetchone(), (0,))
            self.assertEqual(connection.execute(
                "SELECT cents FROM category_budgets WHERE category = 'Food' AND budgetPeriodId = 7").fetchone(),
                (2500,))
            self.assertIsNotNone(connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'index' AND name = 'period_dates'").fetchone())
            connection.execute(
                "INSERT INTO category_budget_periods (name, startDate, endDate) VALUES ('Open', NULL, '2026-12-31')")
            connection.close()

    def testUnnamedBudgetsReceivePersistentUniqueNames(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "budgets.sqlite3"
            connection = openDatabase(path)
            connection.execute("UPDATE category_budget_periods SET name = ''")
            connection.execute(
                "INSERT INTO category_budget_periods (startDate, endDate, name) VALUES ('2025-01-01', '2025-12-31', ' ')")
            connection.execute(
                "INSERT INTO category_budget_periods (startDate, endDate, name) VALUES ('2026-01-01', NULL, 'NAME2')")
            connection.execute(
                "INSERT INTO category_budgets (category, budgetPeriodId, cents) VALUES ('Food', 1, 1234)")
            connection.commit()
            connection.close()
            connection = openDatabase(path)
            self.assertEqual(connection.execute(
                "SELECT name, startDate, endDate FROM category_budget_periods ORDER BY id").fetchall(), [
                    ("Name1", None, None), ("Name3", "2025-01-01", "2025-12-31"),
                    ("NAME2", "2026-01-01", None)])
            self.assertEqual(connection.execute(
                "SELECT cents FROM category_budgets WHERE category = 'Food' AND budgetPeriodId = 1").fetchone(), (1234,))
            connection.close()
            connection = openDatabase(path)
            self.assertEqual([row[0] for row in connection.execute(
                "SELECT name FROM category_budget_periods ORDER BY id")], ["Name1", "Name3", "NAME2"])
            connection.close()
            nullablePath = Path(folder) / "nullable.sqlite3"
            connection = sqlite3.connect(nullablePath)
            connection.execute(
                "CREATE TABLE category_budget_periods (id INTEGER PRIMARY KEY, startDate TEXT, endDate TEXT, name TEXT)")
            connection.execute("INSERT INTO category_budget_periods VALUES (1, NULL, NULL, NULL)")
            connection.commit()
            connection.close()
            connection = openDatabase(nullablePath)
            self.assertEqual(connection.execute("SELECT name FROM category_budget_periods").fetchone(), ("Name1",))
            connection.close()

    def testNewDatabaseHasDefaultCategories(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "new.sqlite3"
            connection = openDatabase(path)
            self.assertEqual(
                [row[0] for row in connection.execute("SELECT name FROM concepts ORDER BY name")],
                sorted(DEFAULT_CATEGORIES))
            self.assertFalse({"CORNELLA", "HIPOCORNELLA"} & set(DEFAULT_CATEGORIES))
            connection.close()
            existing = sqlite3.connect(path)
            existing.execute("DELETE FROM concepts")
            existing.executemany("INSERT INTO concepts (name) VALUES (?)",
                                 [("CUSTOM",), ("CORNELLA",), ("HIPOCORNELLA",)])
            existing.commit()
            existing.close()
            connection = openDatabase(path)
            self.assertEqual(
                connection.execute("SELECT name FROM concepts ORDER BY name").fetchall(),
                [("CORNELLA",), ("CUSTOM",), ("HIPOCORNELLA",)])
            connection.close()

    def testParseBankFormats(self):
        self.assertEqual(parseBankDate("19 nov 2006"), "2006-11-19")
        self.assertEqual(parseBankDate("23/03/2024"), "2024-03-23")
        self.assertEqual(parseBankDate("27 noviembreNov2026"), "2026-11-27")
        self.assertEqual(parseBankDate("20 noviembre 2026"), "2026-11-20")
        self.assertEqual(parseBankAmount("-1.234,56 €"), -123456)
        self.assertEqual(parseBankAmount("+4.212,80€"), 421280)
        self.assertEqual(parseBankAmount("−350,00EUR− 350,00 EUR"), -35000)
        self.assertEqual(parseBankAmount("1.752,64EUR1.752,64 EUR"), 175264)
        with self.assertRaises(ValueError): parseBankDate("30 feb 2024")
        with self.assertRaises(ValueError): parseBankAmount("10,00 EUR 11,00 EUR")
        self.assertEqual(parseBankAmount("0,00"), 0)

    def testImplicitYearAndRelativeDates(self):
        with patch("parseBankDate.date", wraps=date) as clock:
            clock.today.return_value = date(2024, 3, 1)
            for value, expected in (("19 Nov", "2024-11-19"), ("29/02", "2024-02-29"),
                                    ("Hoy", "2024-03-01"), ("ayer", "2024-02-29"),
                                    ("mié 28 feb", "2024-02-28"), ("hoy 1 mar", "2024-03-01"),
                                    ("19 noviembre 2006", "2006-11-19")):
                self.assertEqual(parseBankDate(value), expected)
            with self.assertRaises(ValueError): parseBankDate("30 Feb")

    def testImportTimestampDates(self):
        rows = parsePastedTable(
            "Tipo,Producto,Fecha de inicio,Fecha de finalización,Descripción,Importe\n"
            "Transferir,Ahorros,2026-11-26 10:00:30,2026-11-26 10:00:30,Transfer,100\n"
            "Pago,Actual,2026-10-27 13:15:03,2026-10-28 11:45:50,Store,-35.16")
        columns = detectColumns(rows[0], rows[1:])
        self.assertEqual((columns["date"], columns["description"], columns["amount"]), (2, 4, 5))
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        movements = [(index + 2, row[columns["date"]], row[columns["description"]], row[columns["amount"]], "")
                     for index, row in enumerate(rows[1:])]
        self.assertEqual(importMovements(connection, movements), 2)
        self.assertEqual([row[1:5] for row in getMovements(connection)],
                         [("2026-11-26", "Ingreso", "Transfer", 10000), ("2026-10-27", "Gasto", "Store", 3516)])
        for value in ("2026-02-30 10:00:30", "2026-11-26 25:00:30", "2026-11-26 10:00:30 extra"):
            with self.subTest(value=value), self.assertRaises(ValueError): parseBankDate(value)

    def testImportValidation(self):
        connection = openDatabase(":memory:")
        rows = [(2, "19 nov 2006", "Test", "-1.234,56 €", "Cuenta 1"),
                (3, "20/11/2006", "Ingreso", "150,10 €", "Cuenta 2")]
        self.assertEqual(importMovements(connection, rows), 2)
        self.assertEqual(getMovements(connection)[0][5], "Cuenta 2")
        with self.assertRaisesRegex(ValueError, "Row 4"):
            importMovements(connection, [rows[0], (4, "mal", "Test", "1", "")])
        self.assertEqual(len(getMovements(connection)), 2)
        connection.close()

    def testConsecutiveImportsDetectDuplicateWithDifferentAccount(self):
        connection = openDatabase(":memory:")
        first = (2, "19 nov 2006", "MAS D'EN GALL 2.1", "-2,10", "Cuenta 1")
        second = (2, "19 nov 2006", "MAS D'EN GALL 2.1", "-2,10", "")
        importMovements(connection, [first])
        importMovements(connection, [second])
        movements = getMovements(connection)
        self.assertEqual([movement[5] for movement in movements], ["", "Cuenta 1"])
        self.assertEqual(
            [row[0] for row in connection.execute(
                "SELECT duplicateAccepted FROM movements ORDER BY id")],
            [1, 0])
        self.assertEqual(len(findDuplicateGroups(movements)), 1)
        connection.close()

    def testAcceptZeroAmount(self):
        connection = openDatabase(":memory:")
        row = (2, "19 nov 2006", "Sin importe", "0,00", "")
        self.assertEqual(importMovements(connection, [row]), 1)
        self.assertEqual(getMovements(connection)[0][1:], ("2006-11-19", "Gasto", "Sin importe", 0, ""))
        with self.assertRaises(ValueError): importMovements(connection, [row], {2: "Desconocido"})
        connection.close()

    def testSaveProtectExistingFiles(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "saved.sqlite3"
            connection = openDatabase(":memory:")
            importMovements(connection, [(2, "19 nov 2006", "Test", "-12,50", "Cuenta")])
            saveDatabase(connection, path)
            saved = openExistingDatabase(path)
            self.assertEqual(getMovements(saved)[0][1:], ("2006-11-19", "Gasto", "Test", 1250, "Cuenta"))
            saved.close()
            with self.assertRaises(FileExistsError): saveDatabase(connection, path)
            saved = openExistingDatabase(path)
            self.assertEqual(len(getMovements(saved)), 1)
            saved.close()
            invalid = Path(folder) / "notExpenses.sqlite3"
            sqlite3.connect(invalid).close()
            with self.assertRaises(ValueError): openExistingDatabase(invalid)
            check = sqlite3.connect(invalid)
            try:
                self.assertEqual(check.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall(), [])
            finally:
                check.close()
            connection.close()

    def testUpgradeLegacySplitUsesCompactStorage(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "legacy-split.sqlite3"
            legacy = sqlite3.connect(path)
            legacy.execute(
                "CREATE TABLE movements "
                "(id INTEGER PRIMARY KEY, date TEXT, type TEXT, description TEXT, "
                "cents INTEGER, account TEXT DEFAULT '', duplicateAccepted INTEGER DEFAULT 0)")
            legacy.execute(
                "INSERT INTO movements VALUES "
                "(1, '2026-01-01', 'Gasto', 'Shared payment', 10000, '', 0)")
            legacy.execute(
                "CREATE TABLE movement_decompositions "
                "(id INTEGER PRIMARY KEY, movementId INTEGER, sourceDate TEXT, "
                "sourceDescription TEXT, sourceCents INTEGER, factor REAL, sourceAccount TEXT)")
            legacy.executemany(
                "INSERT INTO movement_decompositions "
                "(movementId, sourceDate, sourceDescription, sourceCents, factor, sourceAccount) "
                "VALUES (1, ?, ?, ?, 0.5, '')",
                (("2026-01-02", "Part A", 10000),
                 ("2026-01-03", "Part B", 10000)))
            legacy.execute(
                "CREATE TABLE decomposition_original_concepts "
                "(movementId INTEGER PRIMARY KEY, originalConcept TEXT)")
            legacy.execute(
                "INSERT INTO decomposition_original_concepts VALUES "
                "(1, 'Shared payment')")
            legacy.commit()
            legacy.close()
            reopened = openExistingDatabase(path)
            tables = {row[0] for row in reopened.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'")}
            self.assertNotIn("movement_decompositions", tables)
            self.assertNotIn("decomposition_original_concepts", tables)
            self.assertEqual(len(getMovements(reopened)), 2)
            self.assertEqual(reopened.execute(
                "SELECT COUNT(*) FROM decomposition_original_movements").fetchone(),
                (1,))
            self.assertEqual(reopened.execute(
                "SELECT originalConcept FROM decomposition_original_movements "
                "WHERE movementId = 1").fetchone(), ("",))
            self.assertEqual(reopened.execute(
                "SELECT COUNT(*) FROM decomposition_created_movements").fetchone(),
                (2,))
            indexes = {row[1] for row in reopened.execute(
                "PRAGMA index_list('movements')")}
            self.assertTrue(
                {"movements_date_id", "movements_description",
                 "movements_duplicate_accepted"} <= indexes)
            reopened.close()

    def testUpgradeExistingDatabase(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "old.sqlite3"
            connection = sqlite3.connect(path)
            connection.execute("CREATE TABLE movements (id INTEGER PRIMARY KEY, date TEXT, type TEXT, description TEXT, cents INTEGER)")
            connection.execute("INSERT INTO movements VALUES (1, '2026-01-01', 'Gasto', 'Test', 1250)")
            connection.commit()
            connection.close()
            connection = openExistingDatabase(path)
            self.assertEqual(getMovements(connection)[0][1:], ("2026-01-01", "Gasto", "Test", 1250, ""))
            connection.close()

    def testAcceptedDuplicatesPersistInCopy(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "saved.sqlite3"
            connection = openDatabase(":memory:")
            importMovements(connection, [(2, "19 nov 2006", "Test", "-1", "")])
            acceptDuplicates(connection, [1])
            saveDatabase(connection, path)
            connection.close()
            reopened = openExistingDatabase(path)
            self.assertEqual(getAcceptedDuplicates(reopened), {1})
            reopened.close()

    def testImportedDuplicateAcceptance(self):
        connection = openDatabase(":memory:")
        rows = [(2, "19 nov 2006", "Uno", "-1", ""), (3, "20 nov 2006", "Dos", "-2", "")]
        importMovements(connection, rows)
        self.assertEqual(getAcceptedDuplicates(connection), {1, 2})
        importMovements(connection, [rows[0], (4, "21 nov 2006", "Tres", "-3", ""), (5, "21 nov 2006", "Tres", "-3", "")])
        self.assertEqual(getAcceptedDuplicates(connection), {1, 2, 4})
        connection.close()

    def testImportApprovalIsAtomic(self):
        connection = openDatabase(":memory:")
        importMovements(connection, [(2, "19 nov 2006", "Test", "-1", "")])
        acceptDuplicates(connection, [1])
        connection.execute("CREATE TRIGGER rejectInsert BEFORE INSERT ON movements BEGIN SELECT RAISE(ABORT, 'rejected'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            importMovements(connection, [(3, "19 nov 2006", "Test", "-1", "")])
        self.assertEqual(getAcceptedDuplicates(connection), {1})
        self.assertEqual(len(getMovements(connection)), 1)
        connection.close()

    def testResolveSheetFromLink(self):
        metadata = {"sheets": [{"properties": {"sheetId": 10, "title": "Primera"}},
                               {"properties": {"sheetId": 20, "title": "Banco's"}}]}
        self.assertEqual(resolveSheetRange("https://docs.google.com/spreadsheets/d/id/edit#gid=20", metadata), "'Banco''s'!A1:ZZ")
        self.assertEqual(resolveSheetRange("id", metadata), "'Primera'!A1:ZZ")
        with self.assertRaises(ValueError): resolveSheetRange("https://docs.google.com/spreadsheets/d/id/edit#gid=99", metadata)

    def testRememberDatabase(self):
        with tempfile.TemporaryDirectory() as folder:
            settings = Path(folder) / "settings.txt"
            database = Path(folder) / "saved.sqlite3"
            with patch.object(rememberDatabase, "settingsPath", settings), patch.object(getLastDatabase, "settingsPath", settings):
                self.assertIsNone(getLastDatabase.getLastDatabase())
                rememberDatabase.rememberDatabase(database)
                self.assertEqual(getLastDatabase.getLastDatabase(), database.resolve())
                settings.write_text("", encoding="utf-8")
                with self.assertRaises(ValueError): getLastDatabase.getLastDatabase()


if __name__ == "__main__":
    unittest.main()
