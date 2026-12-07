from tests.testSupport import prepareSourcePaths

prepareSourcePaths()

import tempfile
import unittest
from datetime import date
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

from calculateCategoryBudgets import calculateCategoryBudgets
from calculateSummary import calculateSummary
from deleteMovement import deleteMovement
from formatAmount import formatAmount
from getMovements import getMovements
from manageCategoryActions import suggestBudgetStart
from monthlyPeriod import dominantMonthKey, monthKeyRange
from openDatabase import openDatabase
from parseAmount import parseAmount
from planBudgetPeriods import formatPeriodEnd, formatPeriodStart, planBudgetPeriods
from saveMovement import saveMovement


class TestExpenses(unittest.TestCase):
    def testLateMonthStartUsesOneAccountingMonth(self):
        self.assertEqual(
            monthKeyRange("2026-01", 25),
            ("2025-12-25", "2026-01-24"))
        self.assertEqual(
            monthKeyRange("2026-12", 25),
            ("2026-11-25", "2026-12-24"))
        self.assertEqual(dominantMonthKey(date(2026, 4, 16), 16), "2026-05")
        self.assertEqual(dominantMonthKey(date(2026, 1, 16), 16), "2026-01")
        self.assertEqual(
            monthKeyRange("2024-02", 31),
            ("2024-01-31", "2024-02-28"))

    def testSuggestBudgetStartFitsLatestPeriod(self):
        with patch("manageCategoryActions.date", wraps=date) as today:
            today.today.return_value = date(2026, 12, 6)
            today.max = date.max
            self.assertEqual(
                suggestBudgetStart([]), "From beginning")
            self.assertEqual(suggestBudgetStart([(1, None, None, "")]), "2026-12-01")
            self.assertEqual(suggestBudgetStart([(1, "2026-12-01", None, "Current")]), "2027-01-01")
            self.assertEqual(suggestBudgetStart([(1, "2027-01-01", "2027-03-15", "Future")]), "2026-12-01")

    def testBudgetInsertionAtDateLimits(self):
        periods, updates, warning = planBudgetPeriods(
            [(1, None, None, "Original", 1)], None, "0001-01-01", None, True, "New")
        self.assertTrue(warning)
        self.assertEqual(
            [(period.name, formatPeriodStart(period.start), formatPeriodEnd(period.end)) for period in periods],
            [("Original", "0001-01-02", None), ("New", "0001-01-01", "0001-01-01")])
        with self.assertRaisesRegex(ValueError, "no dates available"):
            planBudgetPeriods([(1, "9999-12-31", None, "Original", 1)],
                              None, "9999-12-31", None, True, "New")

    def testBudgetProratesPeriodsAndOverrides(self):
        periods = [(1, None, None, ""), (2, "2024-02-01", "2024-02-29", "Winter")]
        budgets = {("Food", 1): 10000, ("Food", 2): 20000}
        ranges = {
            "quarter": ("2024-01-01", "2024-03-31", frozenset()),
            "february": ("2024-01-01", "2024-03-31", frozenset({"2024-02"})),
            "partial": ("2024-01-16", "2024-01-31", frozenset()),
        }
        limits = calculateCategoryBudgets(ranges, ["Food"], {}, periods, budgets)
        self.assertEqual(limits[("quarter", "Food")], 40000)
        self.assertEqual(limits[("february", "Food")], 20000)
        self.assertEqual(limits[("partial", "Food")], Fraction(160000, 31))
        missing = calculateCategoryBudgets(
            {"quarter": ranges["quarter"]}, ["Food"], {}, periods, {("Food", 2): 20000})
        self.assertNotIn(("quarter", "Food"), missing)
        periods.append((3, "2024-03-16", None, "Open"))
        budgets[("Food", 3)] = 31000
        limits = calculateCategoryBudgets(ranges, ["Food"], {}, periods, budgets)
        self.assertEqual(limits[("quarter", "Food")], 61000)

    def testBudgetUsesPeriodWithMostDaysPerMonth(self):
        periods = [(1, None, "2026-10-31", "Old"), (2, "2026-11-01", None, "New")]
        budgets = {("Food", 1): 100000, ("Food", 2): 10000}
        ranges = {
            "october": ("2026-10-25", "2026-11-24", frozenset()),
            "twoMonths": ("2026-10-25", "2026-12-24", frozenset()),
            "selected": ("2026-10-25", "2026-12-24", frozenset({"2026-11"})),
            "partial": ("2026-10-25", "2026-11-09", frozenset()),
        }
        limits = calculateCategoryBudgets(ranges, ["Food"], {}, periods, budgets, monthStartDay=25)
        self.assertEqual(limits[("october", "Food")], 10000)
        self.assertEqual(limits[("twoMonths", "Food")], 20000)
        self.assertEqual(limits[("selected", "Food")], 10000)
        self.assertEqual(limits[("partial", "Food")], Fraction(160000, 31))
        clipped = calculateCategoryBudgets(
            {"october": ranges["october"]}, ["Food"], {}, periods, budgets,
            "2026-10-25", "2026-11-09", monthStartDay=25)
        self.assertEqual(clipped[("october", "Food")], Fraction(160000, 31))
        mergedBudgets = {**budgets, ("Child", 1): 5000, ("Child", 2): 2500}
        merged = calculateCategoryBudgets(
            {"october": ranges["october"]}, ["Food"], {"Child": "Food"},
            periods, mergedBudgets, monthStartDay=25)
        self.assertEqual(merged[("october", "Food")], 12500)
        missing = calculateCategoryBudgets(
            {"october": ranges["october"]}, ["Food"], {}, periods, {("Food", 1): 100000}, monthStartDay=25)
        self.assertNotIn(("october", "Food"), missing)
        tied = [(1, None, "2026-11-15", "Old"), (2, "2026-11-16", None, "New")]
        self.assertEqual(calculateCategoryBudgets(
            {"month": ("2026-11-01", "2026-11-30", frozenset())}, ["Food"], {}, tied, budgets)[("month", "Food")],
            10000)

    def testAmounts(self):
        self.assertEqual(parseAmount(" 12,5 "), 1250)
        self.assertEqual(parseAmount("0.01"), 1)
        self.assertEqual(formatAmount(-1250), "-12,50 €")
        for text in ("", "0", "-1", "1.234", "1,2,3", "1e2"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                parseAmount(text)

    def testPersistMovements(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.sqlite3"
            connection = openDatabase(path)
            for movementType, amount in (("Ingreso", "1000"), ("Gasto", "125,50"), ("Ahorro", "200"), ("Retirada de ahorro", "50")):
                saveMovement(connection, "2026-01-02", movementType, "Test", amount)
            connection.close()
            connection = openDatabase(path)
            self.assertEqual(calculateSummary(getMovements(connection)), (100000, 12550, 15000, 72450))
            expenseId = next(row[0] for row in getMovements(connection) if row[2] == "Gasto")
            deleteMovement(connection, expenseId)
            self.assertEqual(calculateSummary(getMovements(connection)), (100000, 0, 15000, 85000))
            connection.close()

    def testRejectInvalidData(self):
        connection = openDatabase(":memory:")
        for movementDate, movementType, description, amount in (
            ("2026-02-30", "Gasto", "Comida", "1"),
            ("02-01-2026", "Gasto", "Comida", "1"),
            ("2026-01-02", "Otro", "Comida", "1"),
            ("2026-01-02", "Gasto", "  ", "1"),
            ("2026-01-02", "Gasto", "Comida", "0"),
        ):
            with self.subTest(date=movementDate, type=movementType, description=description, amount=amount), self.assertRaises(ValueError):
                saveMovement(connection, movementDate, movementType, description, amount)
        self.assertEqual(getMovements(connection), [])
        connection.close()


if __name__ == "__main__":
    unittest.main()
