from tests.testSupport import prepareSourcePaths

prepareSourcePaths()

from isolateTestDesktop import isolateTestDesktop

isolateTestDesktop()

import math
import sqlite3
import tempfile
import tkinter as tk
import unittest
from datetime import date
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace
from tkinter import font, ttk
from unittest.mock import Mock, patch

import getLastDatabase
import rememberDatabase
from Expenses import Application, start
from acceptDuplicates import acceptDuplicates
from calculateExpenseSupercategories import fullMonthIncomeByMonth
from calculateSummary import calculateSummary
from createChartControls import createTabToolbar
from categoryReference import (
    loadCategoryReference, referenceIndex, referenceMatches)
from compareBank import applyBankChanges, compareBank, comparisonTotals
from clearProjectData import clearProjectData
from detectTable import detectColumns
from exportMovements import exportMovements, movementExportRows
from filterColumn import ColumnFilter
from formatAmount import formatAmount
from findTransferPairs import deleteTransferPairs, transferPairs
from getAcceptedDuplicates import getAcceptedDuplicates
from getMovements import getMovements
from importMovements import importMovements
from manageCategoryMappings import (
    CategoryMappingsView, applyCategoryMappings, groupCategoryConflicts,
    loadAllCategoryMappings, loadCategoryMappings,
    readCategoryMappings, writeCategoryMappings)
from manageCategoryActions import parseBudgetDate
from mergeDatabaseData import applyDatabaseMerge, mergePreviewRows
from openDatabase import DEFAULT_CATEGORIES, openDatabase
from openExistingDatabase import openExistingDatabase
from saveMovement import saveMovement
from parsePastedTable import parsePastedTable
from parseBankAmount import parseBankAmount
from selectColumns import selectColumns
from showBankComparison import BankComparisonView
from showBankConnection import BankConnectionView
from showCategoryComparison import CategoryComparisonView
from showMovementDecomposition import splitMovementDate, weightedCents
from showMovementDecomposition import MovementDecompositionView
from correctIncome import applyIncomeCorrection, incomeCorrectionCandidates
from correctIncome import undoIncomeCorrection
from movementItems import (
    Item, loadMovementItems, loadTicketItems,
    saveMovementItems, saveTicketItems)
from manageProjects import (
    assignmentOptions, deleteMaterial, deleteProject, enableProjectBudget,
    materialRows, projectMaterialRows, projectObjects, projectRows,
    saveMaterial, saveMaterialOrder, saveMovementProject, saveProject)
from manageProducts import (
    deleteProduct, productChoices, productRows, saveProduct)
from manageTickets import (
    ensureTicket, loadTicketById, saveTicket, ticketRows)
from manageSuppliers import deleteSupplier, supplierRows
from manageUnits import unitNames
from showTickets import TicketsView
from showProducts import ProductsView
from showProjectCharts import ProjectChartView, ProjectDetailChartView
from projectTickets.checkProductSanity import (
    findProductInconsistencies)
from showProjects import ProjectsView
from showProjectMaterials import ProjectMaterialsView as ProjectBudgetView
from showMovementItems import MovementItemsView
from showCategoryReference import CategoryReferenceView
from showDatabaseMerge import DatabaseMergeView, mergeActions
from showConceptRules import ConceptRulesView, groupConcepts, normalizeConcept
from showExpenseCategories import (
    ExpenseCategoryChart, categoryColor, comfortableAxisMaximum, groupSmallCategories)
from showGeneric import GenericView
from showInvalidRow import InvalidRowView
from showMonthlySummary import MonthlyChart, MonthlyTotalsTable, monthlyTotals
from showSheet import SheetView
from showTransferPairs import TransferPairsView


deleteTask = deleteMaterial
saveTaskOrder = saveMaterialOrder
taskRows = materialRows


def projectStepRows(connection, projectId):
    return [
        (
            row[0], row[1], row[2], row[3], row[4], row[5],
            row[6], row[7], row[8], row[9])
        for row in projectMaterialRows(connection, projectId)
    ]


def saveBudgetStep(
        connection, projectId, name, startDate, days,
        budget, status, identifier=None, progress=None):
    return saveMaterial(
        connection, projectId, name,
        identifier=identifier, status=status, progress=progress,
        startDate=startDate, days=days, budget=budget)


def saveProjectBudget(
        connection, identifier=None, parentId=None, stage="",
        startDate="", days=1, budget="", status="Planned",
        projectId=None, progress=None):
    return saveMaterial(
        connection, projectId, stage, identifier=identifier,
        startDate=startDate, days=days, budget=budget,
        status=status, progress=progress)


def projectBudgetRows(connection):
    rows = []
    for (projectId,) in connection.execute(
            "SELECT id FROM projects ORDER BY id"):
        for row in projectStepRows(connection, projectId):
            rows.append((
                row[0], None, row[1], row[2], row[3], row[4],
                row[5], row[6], row[8], row[7], row[9]))
    return rows


def saveProjectBudgetMovements(connection, materialId, movementIds):
    with connection:
        connection.execute(
            "DELETE FROM project_material_movements "
            "WHERE materialId = ?", (materialId,))
        connection.executemany(
            "INSERT INTO project_material_movements "
            "(materialId, movementId) VALUES (?, ?)",
            ((materialId, movementId) for movementId in movementIds))


deleteProjectBudget = deleteMaterial


class TestPastedTable(unittest.TestCase):
    def testExportMovementsKeepsCurrentOriginalAndCategory(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        saveMovement(
            connection, "2026-01-01", "Gasto",
            "BANK ORIGINAL", "12,50")
        connection.execute(
            "INSERT INTO movement_concepts (movementId, concept) "
            "VALUES (1, 'Pont')")
        connection.execute(
            "INSERT OR REPLACE INTO concept_categories "
            "(description, category) VALUES ('Pont', 'ALQUILER')")
        rows = movementExportRows(connection)
        self.assertEqual(rows, [
            (1, "2026-01-01", "Gasto", "Pont", "BANK ORIGINAL",
             "ALQUILER", "", "-12,50")])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "movements.csv"
            self.assertEqual(exportMovements(connection, path), 1)
            text = path.read_text(encoding="utf-8-sig")
        self.assertIn(
            "ID,Date,Type,Concept,Original description,Category,Account,Amount",
            text)
        self.assertIn(
            'Pont,BANK ORIGINAL,ALQUILER,,"-12,50"', text)

    def testDateDataAliasDoesNotCompeteWithAmount(self):
        columns = detectColumns(
            ["Data", "Concepte", "Notes", "Charge"],
            [
                ["15/11/2026", "Coffee", "Visa Débito ...8642", "-12,50"],
                ["16/11/2026", "Rent", "Cuenta ...2760", "-500,00"],
                ["17/11/2026", "Salary", "Visa Débito ...7980", "1.200,00"],
            ])
        self.assertEqual(columns["date"], 0)
        self.assertEqual(columns["description"], 1)
        self.assertEqual(columns["account"], 2)
        self.assertEqual(columns["amount"], 3)

    def testColumnDetectionUsesFirstOfDuplicateDateColumns(self):
        columns = detectColumns(
            ["Column 1", "Column 2", "Column 3", "Column 4"],
            [
                ["29/11/2026", "29/11/2026", "Payment one", "-10"],
                ["30/11/2026", "30/11/2026", "Payment two", "-20"],
            ])
        self.assertEqual(columns["date"], 0)

    def testCategoryMappingsExportAndReuse(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        saveMovement(
            connection, "2024-01-01", "Gasto", "Aportacion Dani", "1")
        saveMovement(
            connection, "2024-01-02", "Gasto", "Coffee shop", "2")
        saveMovement(
            connection, "2024-01-03", "Gasto",
            "Coffee shop ID1234", "3")
        connection.execute(
            "INSERT INTO movement_concepts (movementId, concept) "
            "VALUES (1, 'Pont')")
        connection.executemany(
            "INSERT OR REPLACE INTO concept_categories "
            "(description, category) VALUES (?, ?)",
            (("Pont", "ALQUILER"), ("Coffee shop", "COMIDA"),
             ("Coffee shop ID1234", "COMIDA")))
        connection.executemany(
            "UPDATE concepts SET color = ? WHERE name = ?",
            (("#2468AC", "ALQUILER"), ("#CC7744", "COMIDA")))
        mappings = loadCategoryMappings(connection, reduced=True)
        self.assertEqual(mappings, [
            ("Coffee shop", "COMIDA", "#CC7744"),
            ("Pont", "ALQUILER", "#2468AC")])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "mappings.csv"
            writeCategoryMappings(
                path, mappings + [
                    (" Pont ", "alquiler", ""),
                    ("Pónt", "ALQUILER", "#2468AC")])
            self.assertEqual(readCategoryMappings(path), mappings)
            with self.assertRaises(ValueError):
                writeCategoryMappings(
                    path, mappings + [("Pont", "COMUN", "")])
        target = openDatabase(":memory:")
        self.addCleanup(target.close)
        saveMovement(target, "2024-01-03", "Gasto", "Pont", "3")
        saveMovement(
            target, "2024-01-04", "Gasto",
            "Coffee shop ID9999", "4")
        self.assertEqual(applyCategoryMappings(target, mappings), 0)
        self.assertEqual(dict(target.execute(
            "SELECT description, category FROM concept_categories "
            "WHERE description IN "
            "('Pont', 'Coffee shop', 'Coffee shop ID9999')")),
            {"Pont": "ALQUILER", "Coffee shop": "COMIDA",
             "Coffee shop ID9999": "COMIDA"})
        self.assertEqual(
            dict(target.execute(
                "SELECT name, color FROM concepts "
                "WHERE name IN ('ALQUILER', 'COMIDA')")),
            {"ALQUILER": "#2468AC", "COMIDA": "#CC7744"})
        target.execute(
            "UPDATE concept_categories SET category = 'COMUN' "
            "WHERE description = 'Pont'")
        combined, conflicts = loadAllCategoryMappings([
            ("First", connection), ("Second", target)], reduced=True)
        self.assertIn(
            ("Coffee shop", "COMIDA", "#CC7744"), combined)
        self.assertIn(
            ("Pont", "ALQUILER", "#2468AC"), combined)
        self.assertEqual(
            {(database, concept, category)
             for database, concept, category in conflicts},
            {("First", "Pont", "ALQUILER"),
             ("Second", "Pont", "COMUN")})
        grouped = groupCategoryConflicts(conflicts)
        self.assertEqual(len(grouped), 1)
        self.assertEqual(grouped[0][0], "Pont")
        self.assertEqual(grouped[0][1], {
            "First": ["ALQUILER"], "Second": ["COMUN"]})

    def testReducedAmazonTypo(self):
        descriptions = ["AMAZON ID123", "amazo ID456", "camazo ID789"]
        self.assertEqual(groupConcepts(descriptions, [(1, "amazon", "Amazon")], True),
                         {"Amazon": ["AMAZON ID123", "amazo ID456"], "camazo": ["camazo ID789"]})
        self.assertEqual(len(groupConcepts(descriptions, [], True)), 3)

    def testAutomaticReducedConcepts(self):
        descriptions = ["Café Central", "CAFE CENTRAL", "Store ID123", "Store ID456", "STORE",
                        "Bakery AB123", "bakery CD456", "Market 123", "Market 456", "Single ID123"]
        groups = groupConcepts(descriptions, [], True)
        self.assertIn({"Café Central", "CAFE CENTRAL"}, [set(members) for members in groups.values()])
        self.assertEqual(set(groups["STORE"]), {"Store ID123", "Store ID456", "STORE"})
        self.assertEqual(set(groups["Bakery"]), {"Bakery AB123", "bakery CD456"})
        self.assertIn("Market 123", groups)
        self.assertIn("Market 456", groups)
        self.assertIn("Single", groups)
        self.assertEqual(groups["Single"], ["Single ID123"])
        self.assertEqual(len(groupConcepts(descriptions, [], False)), len(descriptions))

    def testAutomaticReductionRespectsRuleConflicts(self):
        descriptions = ["Shop ID1", "Shop ID2", "Shop ID1 X1234", "Shop ID1 Y1234", "Cafe Metro"]
        rules = [(1, "cafe", "Coffee"), (2, "metro", "Transport")]
        groups = groupConcepts(descriptions, rules, True)
        self.assertEqual(groups["Cafe Metro"], ["Cafe Metro"])
        self.assertEqual(groups["Shop"], ["Shop ID1", "Shop ID2"])
        self.assertEqual(groups["Shop ID1 X1234"], ["Shop ID1 X1234"])
        self.assertEqual(groups["Shop ID1 Y1234"], ["Shop ID1 Y1234"])
        self.assertEqual(len(groupConcepts(["Shop IDENTITY", "Shop IDENTITY2"], [], True)), 2)
        numbered = ["Warehouse N 1203", "Warehouse Nº 1204", "Warehouse No. 1205",
                    "Warehouse NUMERO 1206"]
        self.assertEqual(set(groupConcepts(numbered, [], True)), {"Warehouse"})
        prefixed = ["N 2026070000933531 Ayuntamiento de Bilbao",
                    "N 2026080000941122 AYUNTAMIENTO DE BILBAO",
                    "2026090000958833 Ayuntamiento de Bilbao"]
        grouped = groupConcepts(prefixed, [], True)
        self.assertEqual(len(grouped), 1)
        self.assertEqual({normalizeConcept(name) for name in grouped},
                         {"ayuntamiento de bilbao"})

    def testReferenceMatching(self):
        rows = [("Food", "Market"), ("Other", "Market Special"),
                ("Leisure", "Cinema"), ("Leisure", "Cinema Central"),
                ("A", "Coin"), ("B", "coin"), ("Food", "Bar")]
        index = referenceIndex(rows)
        self.assertEqual(referenceMatches("MARKET SPECIAL 123", index), {"Other"})
        self.assertEqual(
            referenceMatches("1234MARKET SPECIAL 123", index),
            {"Other"})
        self.assertEqual(referenceMatches("Supermarket", index), set())
        self.assertEqual(referenceMatches("Bar 123", index), set())
        self.assertEqual(referenceMatches("COIN", index), {"A", "B"})
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "reference.tsv"
            path.write_text("Category\tConcept\nFood\tMarket\n", encoding="utf-8")
            self.assertEqual(loadCategoryReference(path), [("Food", "Market")])
            path.write_text("Category\tConcept\nFood\tMarket\textra\n", encoding="utf-8")
            with self.assertRaises(ValueError): loadCategoryReference(path)

    def testSupportedTables(self):
        examples = (
            ('Fecha\tConcepto\tImporte\n19 nov 2006\tCompra\t-12,50', "-12,50"),
            ('Fecha;Concepto;Importe\n19 nov 2006;Compra;-12,50', "-12,50"),
            ('Fecha,Concepto,Importe\n19 nov 2006,"Compra, tienda","-12,50"', "-12,50"),
            ('"Fecha; valor",Concepto,Importe\n19 nov 2006,Compra,"-12,50"', "-12,50"),
        )
        for text, amount in examples:
            with self.subTest(text=text):
                rows = parsePastedTable(text)
                self.assertEqual(len(rows[0]), 3)
                self.assertEqual(rows[1][2], amount)

    def testRejectMalformedTable(self):
        for text in ("", "sin separadores", 'Fecha,Concepto,Importe\n19 nov 2006,"Compra', "Fecha,Concepto,Importe\n19 nov 2006,Compra,-12,50"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                parsePastedTable(text)


class TestImportWindows(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.connection = openDatabase(":memory:")
        self.messagePatches = [
            patch("tkinter.messagebox.askyesno", return_value=False),
            patch("tkinter.messagebox.askyesnocancel", return_value=False),
            patch("tkinter.messagebox.showinfo", return_value=None),
            patch("tkinter.messagebox.showwarning", return_value=None),
            patch("tkinter.messagebox.showerror", return_value=None),
        ]
        for messagePatch in self.messagePatches:
            messagePatch.start()
            self.addCleanup(messagePatch.stop)

    def tearDown(self):
        self.connection.close()
        self.root.destroy()

    def testConceptMovementTooltipDisplays(self):
        saveMovement(self.connection, "2024-01-01", "Gasto", "Food", "3")
        app = Application(self.root, self.connection)
        app.tabs.select(app.uniqueFrame)
        self.root.geometry("1200x600")
        self.root.deiconify()
        self.root.update()
        item = app.conceptsTable.get_children()[0]
        x, y, width, height = app.conceptsTable.bbox(item, "description")
        app.showConceptMovementsAt(x + width // 2, y + height // 2)
        self.assertIn("Food", app.conceptTooltip.cget("text"))
        app.hideConceptMovements()
        self.assertFalse(app.conceptTooltip.winfo_manager())

    def testExpenseChartTooltipDisplaysAndHides(self):
        chart = ExpenseCategoryChart(self.root)
        chart.showTooltip("Food: 12,50 €", SimpleNamespace(x_root=100, y_root=100))
        self.assertEqual(chart.tooltipLabel.cget("text"), "Food: 12,50 €")
        chart.hideBarDetails()
        self.assertEqual(chart.tooltip.state(), "withdrawn")
        chart.destroy()

    def testComparisonDatabaseLoadingRestoresCursor(self):
        view = BankComparisonView(self.root, lambda: self.connection, lambda: None)
        with patch("showBankComparison.messagebox.showinfo") as info:
            view.loadComparisonRows(self.connection)
        info.assert_called_once()
        self.assertEqual(view.window.cget("cursor"), "")
        view.close()

    def testSheetSelectionUpdatesStatusBeforeLoading(self):
        view = SheetView(self.root, lambda: self.connection, lambda: None)
        with patch("showSheet.filedialog.askopenfilename", return_value="example.gsheet"), patch(
                "getSheetInfo.getSheetInfo", return_value=("sheet-id", ["BANCO"])), patch.object(
                view, "loadSheet") as load:
            view.selectSheet()
        self.assertEqual((view.sheetId, view.sheetTab.get()), ("sheet-id", "BANCO"))
        load.assert_called_once()
        view.window.destroy()

    def testCategoryReferenceImportIsPersisted(self):
        view = CategoryReferenceView(self.root, self.connection, Mock())
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "reference.csv"
            path.write_text(
                "Concept,Category,Color\n"
                "Shelves,Works,#2468AC\n", encoding="utf-8")
            with patch(
                    "showCategoryReference.filedialog.askopenfilename",
                    return_value=str(path)):
                view.loadTableFile()
        item = view.referenceTable.get_children()[0]
        self.assertIn("referenceNew", view.referenceTable.item(item, "tags"))
        self.assertEqual(view.referenceTable.set(item, "decision"), "Update")
        view.saveReference()
        self.assertFalse(view.window.winfo_exists())
        self.assertEqual(
            self.connection.execute(
                "SELECT category, description FROM concept_categories "
                "WHERE description = 'Shelves'").fetchall(),
            [("Works", "Shelves")])
        self.assertEqual(
            self.connection.execute(
                "SELECT name FROM concepts WHERE name = 'Works'").fetchall(),
            [("Works",)])
        self.assertEqual(
            self.connection.execute(
                "SELECT color FROM concepts WHERE name = 'Works'").fetchone(),
            ("#2468AC",))
        self.assertEqual(loadCategoryReference(connection=self.connection),
                         [("Works", "Shelves")])

    def testCategoryColorsAllowPartiallyBuiltApplication(self):
        app = Application(self.root, self.connection)
        tableFilter = app.tableFilter
        del app.tableFilter
        del app.duplicatesTable
        del app.conceptsFilter
        del app.availableConceptsFilter
        app.applyCategoryRowColors()
        tableFilter.setCategoryRowColors = Mock()
        app.tableFilter = tableFilter
        app.applyCategoryRowColors()
        tableFilter.setCategoryRowColors.assert_called_once_with(
            app.categoryColors, "category")

    def testImportCategoryColorsOnlyUpdatesActiveDatabase(self):
        app = Application(self.root, self.connection, multiDatabase=True)
        other = openDatabase(":memory:")
        self.addCleanup(other.close)
        saveMovement(other, "2024-01-01", "Gasto", "Coffee", "1")
        active = app.addDatabaseTab(other)
        beforeFirst = dict(self.connection.execute("SELECT name, color FROM concepts"))
        beforeColors = dict(other.execute("SELECT name, color FROM concepts"))
        beforeMappings = other.execute("SELECT * FROM concept_categories").fetchall()
        menu = self.root.nametowidget(self.root["menu"])
        fileMenu = menu.nametowidget(menu.entrycget(0, "menu"))
        index = next(i for i in range(fileMenu.index("end") + 1)
                     if fileMenu.type(i) != "separator" and fileMenu.entrycget(i, "label") == "Import")
        importMenu = fileMenu.nametowidget(fileMenu.entrycget(index, "menu"))
        colorIndex = next(i for i in range(importMenu.index("end") + 1)
                          if importMenu.entrycget(i, "label") == "ConceptCategoryColor")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "mappings.csv"
            path.write_text(
                "Concept,Category,Color\n"
                "Coffee,comida,#123456\nCoffee,ALQUILER,#654321\n"
                "Other,COMIDA,123456\nUnknown,Missing,#ABCDEF\nEmpty,TRANSPORTE,\n",
                encoding="utf-8-sig")
            with patch("importCategoryColors.filedialog.askopenfilename", return_value=str(path)), \
                    patch("importCategoryColors.messagebox.showinfo") as info:
                importMenu.invoke(colorIndex)
        beforeColors.update({"COMIDA": "#123456", "ALQUILER": "#654321"})
        self.assertEqual(dict(other.execute("SELECT name, color FROM concepts")), beforeColors)
        self.assertEqual(dict(self.connection.execute("SELECT name, color FROM concepts")), beforeFirst)
        self.assertEqual(other.execute("SELECT * FROM concept_categories").fetchall(), beforeMappings)
        self.assertEqual(active.categoryColors["COMIDA"], "#123456")
        self.assertEqual(active.expenseCategoryChart.categoryColors["ALQUILER"], "#654321")
        self.assertIn("2 category", info.call_args.args[1])

    def testImportCategoryColorsRejectsInvalidFilesWithoutChanges(self):
        app = Application(self.root, self.connection)
        before = list(self.connection.execute("SELECT name, color FROM concepts ORDER BY name"))
        examples = (
            "Concept,Category,Color\nA,COMIDA,#123456\nB,COMIDA,#654321\n",
            "Concept,Category,Color\nA,COMIDA,#123456\nB,ALQUILER,wrong\n",
            "Concept,Category\nA,COMIDA\n",
        )
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "mappings.csv"
            for text in examples:
                with self.subTest(text=text):
                    path.write_text(text, encoding="utf-8")
                    with patch("importCategoryColors.filedialog.askopenfilename", return_value=str(path)), \
                            patch("importCategoryColors.messagebox.showerror") as error:
                        app.importCategoryColors()
                    error.assert_called_once()
                    self.assertEqual(list(self.connection.execute(
                        "SELECT name, color FROM concepts ORDER BY name")), before)
            self.connection.execute("INSERT INTO concepts (name, color) VALUES ('cómida', '#ABCDEF')")
            before = list(self.connection.execute("SELECT name, color FROM concepts ORDER BY name"))
            path.write_text("Category,Concept,Color\nALQUILER,A,#123456\nCOMIDA,B,#654321\n", encoding="utf-8")
            with patch("importCategoryColors.filedialog.askopenfilename", return_value=str(path)), \
                    patch("importCategoryColors.messagebox.showerror") as error:
                app.importCategoryColors()
            error.assert_called_once()
            self.assertEqual(list(self.connection.execute(
                "SELECT name, color FROM concepts ORDER BY name")), before)

    def testCategoryReferenceLoadsExportedFile(self):
        view = CategoryReferenceView(self.root, self.connection, Mock())
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "reference.csv"
            path.write_text(
                "Concept,Category\nMarket,Food\n", encoding="utf-8")
            with patch("showCategoryReference.filedialog.askopenfilename",
                       return_value=str(path)):
                view.loadTableFile()
        self.assertEqual(len(view.pending), 1)
        self.assertEqual(
            view.referenceTable.set(
                view.referenceTable.get_children()[0], "concept"), "Market")

    def testCategoryFileShowsAlreadyRowsInFinalPreview(self):
        self.connection.execute(
            "INSERT INTO concept_categories (description, category) "
            "VALUES ('Market', 'Food')")
        view = CategoryReferenceView(
            self.root, self.connection, Mock(), showSaved=False)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "reference.csv"
            path.write_text(
                "Concept,Category\nMarket,Food\n",
                encoding="utf-8")
            view.loadTablePath(path)
        item = view.referenceTable.get_children()[0]
        self.assertEqual(
            view.referenceTable.set(item, "status"), "Already")
        self.assertFalse(
            view.referenceTable.item(item, "tags"))
        self.assertEqual(
            view.referenceTable.set(item, "decision"), "")
        self.assertEqual(view.pending, {})

    def testUnrecognizedCategoryFileOpensTablePreparer(self):
        view = CategoryReferenceView(
            self.root, self.connection, Mock(), showSaved=False)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "unrecognized.csv"
            path.write_text(
                "Name,Type\nMarket,Food\n", encoding="utf-8")
            with patch.object(
                    view, "prepareTablePath") as prepare:
                view.loadTablePath(path)
        prepare.assert_called_once_with(path)
        view.window.destroy()

    def testCategoryReferenceButtonChoosesFileBeforeOpeningView(self):
        app = Application(
            self.root, self.connection, multiDatabase=True)
        second = app.addDatabaseTab(openDatabase(":memory:"))
        with patch(
                "Expenses.filedialog.askopenfilename",
                return_value="C:\\mappings.csv") as choose, patch.object(
                CategoryReferenceView, "loadTablePath") as load:
            view = app.importCategoryReference(True)
        choose.assert_called_once()
        load.assert_called_once_with("C:\\mappings.csv")
        self.assertEqual(len(view.databaseChoices), 1)
        self.assertIs(
            view.databaseChoices[0][1], app.connection)
        self.assertFalse(view.showSaved)
        view.window.destroy()
        second.connection.close()

    def testCategoryMappingsIncludeSavedReferencesWithoutReduction(self):
        self.connection.execute(
            "INSERT INTO concept_categories (description, category) "
            "VALUES ('Historical rent reference', 'ALQUILER')")
        mappings = loadCategoryMappings(
            self.connection, reduced=False)
        self.assertIn(
            ("Historical rent reference", "ALQUILER",
             self.connection.execute(
                 "SELECT color FROM concepts WHERE name = 'ALQUILER'"
             ).fetchone()[0]),
            mappings)

    def testMainConceptsTableShowsImportedUnusedMappings(self):
        self.connection.execute(
            "INSERT INTO concept_categories (description, category) "
            "VALUES ('Historical rent reference', 'ALQUILER')")
        app = Application(self.root, self.connection)
        app.refresh()
        item = next(
            item for item in app.conceptsTable.get_children()
            if app.conceptsTable.set(item, "description")
            == "Historical rent reference")
        self.assertEqual(
            app.conceptsTable.set(item, "category"), "ALQUILER")
        self.assertEqual(
            app.conceptsTable.set(item, "used"), "No")

    def testCategoryLookupChecksFullAndReducedConceptInBothModes(self):
        saveMovement(
            self.connection, "2024-01-01", "Gasto",
            "Coffee shop REF123", "2")
        self.connection.execute(
            "INSERT INTO concept_categories (description, category) "
            "VALUES ('Coffee shop', 'COMIDA')")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        for reduced in (True, False):
            app.activeReducedConcepts = reduced
            app.reducedConcepts.set(reduced)
            app.refresh()
            self.assertEqual(
                app.movementCategory(1, "Coffee shop REF123"), "COMIDA")
            movementItem = app.table.get_children()[0]
            self.assertEqual(
                app.table.set(movementItem, "category"), "COMIDA")

    def testConceptOrderPrioritizesUncategorizedThenUsed(self):
        saveMovement(
            self.connection, "2024-01-01", "Gasto",
            "Used uncategorized", "1")
        saveMovement(
            self.connection, "2024-01-02", "Gasto",
            "Used categorized", "1")
        self.connection.execute(
            "INSERT INTO concept_categories (description, category) "
            "VALUES ('Used categorized', 'ALQUILER') "
            "ON CONFLICT(description) DO UPDATE "
            "SET category = excluded.category")
        self.connection.execute(
            "INSERT INTO concept_categories (description, category) "
            "VALUES ('Unused categorized', 'COMIDA')")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        rows = [
            (app.conceptsTable.set(item, "description"),
             app.conceptsTable.set(item, "category"),
             app.conceptsTable.set(item, "used"))
            for item in app.conceptsTable.get_children()]
        self.assertLess(
            rows.index(("Used uncategorized", "", "Yes")),
            rows.index(("Used categorized", "ALQUILER", "Yes")))
        self.assertLess(
            rows.index(("Used categorized", "ALQUILER", "Yes")),
            rows.index(("Unused categorized", "COMIDA", "No")))
        self.assertIn("Used: 2", app.conceptsCount.get())
        self.assertIn("Concepts: 3", app.conceptsCount.get())
        self.assertIn("Uncategorized: 1", app.conceptsCount.get())

    def testReducedToggleOnlyChangesDisplayedConceptRows(self):
        saveMovement(
            self.connection, "2024-01-01", "Gasto",
            "Coffee REF123", "1")
        saveMovement(
            self.connection, "2024-01-02", "Gasto",
            "Coffee REF456", "1")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        reducedSummary = app.conceptsCount.get()
        reducedRows = len(app.conceptsTable.get_children())
        app.activeReducedConcepts = False
        app.reducedConcepts.set(False)
        app.refresh()
        self.assertGreater(
            len(app.conceptsTable.get_children()), reducedRows)
        self.assertEqual(
            app.conceptsCount.get(), reducedSummary)

    def testLegacyReferenceDoesNotOverwriteRealCategory(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "legacy.sqlite3"
            connection = openDatabase(path)
            connection.execute(
                "CREATE TABLE category_reference "
                "(category TEXT, concept TEXT)")
            connection.execute(
                "INSERT INTO concept_categories (description, category) "
                "VALUES ('Market', 'COMIDA')")
            connection.execute(
                "INSERT INTO category_reference (category, concept) "
                "VALUES ('Old category', 'Market')")
            connection.commit()
            connection.close()
            migrated = openExistingDatabase(path)
            try:
                self.assertEqual(
                    migrated.execute(
                        "SELECT category FROM concept_categories "
                        "WHERE description = 'Market'").fetchone(),
                    ("COMIDA",))
                self.assertFalse(migrated.execute(
                    "SELECT 1 FROM sqlite_master "
                    "WHERE type = 'table' "
                    "AND name = 'category_reference'").fetchone())
            finally:
                migrated.close()

    def testGenericLoadsAndPreparesUniqueExcelTable(self):
        from openpyxl import Workbook

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "movements.xlsx"
            workbook = Workbook()
            sheet = workbook.active
            sheet.title = "Movements"
            sheet.append(["Last movements", "Report"])
            sheet.append(["Account", "DANI"])
            sheet.append(["Generated", "02/12/2026"])
            sheet.append([])
            sheet.append([
                "F.Valor", "Fecha", "Movimiento",
                "Concepto", "Importe", "Divisa",
                "Referencia", "Cuenta"])
            sheet.append([
                "2026-12-01", "2026-12-01", "Pago",
                "Coffee", -3.5, "EUR", "REF123", "ES12"])
            workbook.create_sheet("Notes")
            workbook.save(path)
            view = GenericView(
                self.root, lambda: self.connection, lambda: None)
            with patch(
                    "showGeneric.filedialog.askopenfilename",
                    return_value=str(path)):
                view.loadTableFile()
            self.assertEqual(len(view.rows), 1)
            self.assertEqual(
                [row[:8] for row in view.rows],
                [[
                    "2026-12-01", "2026-12-01", "Pago",
                    "Coffee", "-3.5", "EUR", "REF123", "ES12"]])
            self.assertEqual(
                view.status.get().split(" · ")[0], "1 rows")
            view.window.destroy()

    def testImportAutomaticallySkipsAmountsBelowOneEuro(self):
        view = GenericView(
            self.root, lambda: self.connection, lambda: None)
        view.text.insert(
            "1.0",
            "Date\tDescription\tAmount\n"
            "2026-12-01\tTiny\t-0,50\n"
            "2026-12-02\tOne\t-1,00\n"
            "2026-12-03\tNormal\t-2,00")
        view.prepareTable()
        self.assertEqual(set(view.table.selection()), {"1", "2"})
        view.window.destroy()

    def testChangingHeaderOptionRepreparesTable(self):
        view = GenericView(
            self.root, lambda: self.connection, lambda: None)
        view.text.insert(
            "1.0",
            "Date\tDescription\tAmount\n"
            "2026-12-01\tCoffee\t-2,00")
        view.prepareTable()
        self.assertEqual(len(view.rows), 1)
        view.hasHeaders.set(False)
        self.root.update()
        self.assertEqual(len(view.rows), 2)
        view.window.destroy()

    def testCategoryReferenceDeletesAllSavedRows(self):
        self.connection.executemany(
            "INSERT OR REPLACE INTO concept_categories "
            "(description, category) VALUES (?, ?)",
            (("Market", "Food"), ("Road", "Transport")))
        self.connection.execute(
            "INSERT OR IGNORE INTO concepts (name) VALUES ('Food')")
        onSave = Mock()
        view = CategoryReferenceView(self.root, self.connection, onSave)
        saved = {
            view.referenceTable.set(item, "concept"): item
            for item in view.referenceTable.get_children()}
        self.assertEqual(
            view.referenceTable.set(
                saved["Market"], "currentCategory"), "Food")
        self.assertEqual(
            view.referenceTable.set(
                saved["Market"], "newCategory"), "Food")
        with patch("showCategoryReference.messagebox.askyesno",
                   return_value=True):
            view.deleteSavedReferences()
        self.assertEqual(self.connection.execute(
            "SELECT COUNT(*) FROM concept_categories "
            "WHERE category != ''").fetchone()[0], 0)
        self.assertEqual(self.connection.execute(
            "SELECT COUNT(*) FROM concepts WHERE name = 'Food'").fetchone()[0], 1)
        self.assertEqual(view.referenceTable.get_children(), ())
        onSave.assert_called_once_with()

    def testCleanReferencesOpensFreshFile(self):
        self.connection.execute(
            "INSERT INTO concept_categories (description, category) "
            "VALUES ('Market', 'Food')")
        view = CategoryReferenceView(
            self.root, self.connection, Mock())
        with patch(
                "showCategoryReference.messagebox.askyesno",
                return_value=True), patch.object(
                view, "loadTableFile") as load:
            view.cleanReferences()
        self.assertEqual(
            self.connection.execute(
                "SELECT COUNT(*) FROM concept_categories "
                "WHERE category != ''").fetchone(),
            (0,))
        load.assert_called_once()

    def testCategoryReferencePutsConflictsFirstAndRequiresAcceptance(self):
        self.connection.execute(
            "INSERT INTO concept_categories (description, category) "
            "VALUES ('Market', 'Old')")
        view = CategoryReferenceView(self.root, self.connection, Mock())
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "reference.csv"
            path.write_text(
                "Concept,Category,Color\n"
                "Market,Food,#123456\n"
                "Transport,Road,\n", encoding="utf-8")
            with patch(
                    "showCategoryReference.filedialog.askopenfilename",
                    return_value=str(path)):
                view.loadTableFile()
        table = view.referenceTable
        items = table.get_children()
        self.assertEqual(table.set(items[0], "status"), "Conflict")
        self.assertEqual(
            table.set(items[0], "currentCategory"), "Old")
        self.assertEqual(
            table.set(items[0], "newCategory"), "Food")
        self.assertEqual(table.set(items[0], "decision"), "Omit")
        self.assertIn("referenceConflict", table.item(items[0], "tags"))
        self.assertEqual(table.set(items[1], "status"), "Update")
        self.assertEqual(
            table.set(items[1], "currentCategory"), "N/A")
        self.assertEqual(table.set(items[1], "decision"), "Update")
        self.assertIn("referenceNew", table.item(items[1], "tags"))
        view.saveReference()
        self.assertEqual(
            set(self.connection.execute(
                "SELECT description, category FROM concept_categories "
                "WHERE category != ''")),
            {("Market", "Old"), ("Transport", "Road")})

    def testCategoryReferenceImportAppliesToAllOpenDatabases(self):
        second = openDatabase(":memory:")
        self.addCleanup(second.close)
        self.connection.execute(
            "INSERT INTO concept_categories (description, category) "
            "VALUES ('Market', 'Old one')")
        second.execute(
            "INSERT INTO concept_categories (description, category) "
            "VALUES ('Market', 'Old two')")
        saveMovement(
            self.connection, "2024-01-01", "Gasto",
            "BANK MARKET STORE", "1")
        onSave = Mock()
        view = CategoryReferenceView(
            self.root, self.connection, onSave,
            databaseChoices=[
                ("First", self.connection), ("Second", second)])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "reference.csv"
            path.write_text(
                "Concept,Category,Color\n"
                "Market,Shopping,#123456\n", encoding="utf-8")
            with patch(
                    "showCategoryReference.filedialog.askopenfilename",
                    return_value=str(path)):
                view.loadTableFile()
        rows = {
            view.referenceTable.set(item, "source"): item
            for item in view.referenceTable.get_children()}
        self.assertEqual(set(rows), {"First", "Second"})
        self.assertEqual(
            view.referenceTable.set(rows["First"], "currentCategory"),
            "Old one")
        self.assertEqual(
            view.referenceTable.set(rows["Second"], "currentCategory"),
            "Old two")
        self.assertEqual(
            view.referenceTable.set(rows["First"], "used"), "Yes")
        self.assertEqual(
            view.referenceTable.set(rows["Second"], "used"), "No")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "newer.csv"
            path.write_text(
                "Concept,Category,Color\n"
                "Market,Shopping latest,#654321\n", encoding="utf-8")
            with patch(
                    "showCategoryReference.filedialog.askopenfilename",
                    return_value=str(path)):
                view.loadTableFile()
        rows = {
            view.referenceTable.set(item, "source"): item
            for item in view.referenceTable.get_children()}
        self.assertEqual(set(rows), {"First", "Second"})
        for item in rows.values():
            self.assertEqual(
                view.referenceTable.set(item, "newCategory"),
                "Shopping latest")
            self.assertIn(
                "Pending: Shopping",
                view.referenceTable.set(item, "currentCategory"))
            view.referenceTable.set(item, "decision", "Update")
        view.saveReference()
        for connection in (self.connection, second):
            self.assertEqual(
                connection.execute(
                    "SELECT category, description "
                    "FROM concept_categories "
                    "WHERE description = 'Market'").fetchall(),
                [("Shopping latest", "Market")])
            self.assertEqual(
                connection.execute(
                    "SELECT color FROM concepts "
                    "WHERE name = 'Shopping latest'"
                ).fetchone(), ("#654321",))
        onSave.assert_called_once_with()

    def testCategoryReferenceViewShowsOpenDatabaseConflicts(self):
        second = openDatabase(":memory:")
        self.addCleanup(second.close)
        self.connection.execute(
            "INSERT INTO concept_categories (description, category) "
            "VALUES ('Housing payment', 'ALQUILER')")
        second.execute(
            "INSERT INTO concept_categories (description, category) "
            "VALUES ('Housing payment', 'COMUN')")
        view = CategoryReferenceView(
            self.root, self.connection, Mock(),
            databaseChoices=[
                ("First", self.connection), ("Second", second)],
            unified=True)
        item = view.referenceTable.get_children()[0]
        rows = {
            view.referenceTable.set(item, "source"): item
            for item in view.referenceTable.get_children()}
        self.assertEqual(set(rows), {"First", "Second"})
        self.assertEqual(
            view.referenceTable.set(rows["First"], "status"), "Already")
        self.assertEqual(
            view.referenceTable.set(rows["Second"], "status"), "Conflict")
        self.assertEqual(
            view.referenceTable.set(
                rows["Second"], "newCategory"), "ALQUILER")
        self.assertEqual(
            view.referenceTable.set(
                rows["Second"], "currentCategory"), "COMUN")
        view.referenceTable.selection_set(rows["Second"])
        view.setDecision("Update")
        view.saveReference()
        self.assertEqual(
            second.execute(
                "SELECT category FROM concept_categories "
                "WHERE description = 'Housing payment'").fetchone(),
            ("ALQUILER",))

    def testIdenticalMappingsAcrossDatabasesUseOneRow(self):
        second = openDatabase(":memory:")
        self.addCleanup(second.close)
        for connection in (self.connection, second):
            connection.execute(
                "INSERT INTO concept_categories (description, category) "
                "VALUES ('Housing payment', 'ALQUILER')")
        view = CategoryReferenceView(
            self.root, self.connection, Mock(),
            databaseChoices=[
                ("First", self.connection), ("Second", second)])
        rows = [
            item for item in view.referenceTable.get_children()
            if view.referenceTable.set(
                item, "concept") == "Housing payment"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(
            view.referenceTable.set(rows[0], "source"), "All SQL")
        self.assertEqual(
            view.referenceTable.set(rows[0], "status"), "Already")
        self.assertFalse(
            view.referenceTable.item(rows[0], "tags"))

    def testMissingMappingShowsOneSourceThenUnifiesToAllDatabases(self):
        second = openDatabase(":memory:")
        self.addCleanup(second.close)
        self.connection.execute(
            "INSERT INTO concept_categories (description, category) "
            "VALUES ('Housing payment', 'ALQUILER')")
        view = CategoryReferenceView(
            self.root, self.connection, Mock(),
            databaseChoices=[
                ("First", self.connection), ("Second", second)],
            unified=True)
        rows = view.referenceTable.get_children()
        self.assertEqual(len(rows), 1)
        self.assertEqual(
            view.referenceTable.set(rows[0], "source"), "First")
        self.assertEqual(
            view.referenceTable.set(rows[0], "status"), "Already")
        view.saveReference()
        self.assertEqual(
            second.execute(
                "SELECT category FROM concept_categories "
                "WHERE description = 'Housing payment'").fetchone(),
            ("ALQUILER",))

    def testCategoryReferenceBulkConflictDecisions(self):
        self.connection.executemany(
            "INSERT OR REPLACE INTO concept_categories "
            "(description, category) VALUES (?, ?)",
            (("Market", "Food"), ("Rent", "Home")))
        view = CategoryReferenceView(
            self.root, self.connection, Mock())
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "reference.csv"
            path.write_text(
                "Concept,Category\n"
                "Market,Shopping\n"
                "Rent,Housing\n", encoding="utf-8")
            with patch(
                    "showCategoryReference.filedialog.askopenfilename",
                    return_value=str(path)):
                view.loadTableFile()
        table = view.referenceTable
        table.selection_set(table.get_children())
        view.setDecision("Update")
        self.assertEqual(
            [table.set(item, "decision")
             for item in table.get_children()],
            ["Update", "Update"])
        self.assertTrue(all(
            "referenceNew" in table.item(item, "tags")
            for item in table.get_children()))
        view.setDecision("Omit")
        view.saveReference()
        self.assertEqual(
            dict(self.connection.execute(
                "SELECT description, category "
                "FROM concept_categories "
                "WHERE category != ''")),
            {"Market": "Food", "Rent": "Home"})

    def testUncategorizedConceptsAppearFirstWithoutMovingOnAssignment(self):
        for description in ("Zulu", "Alpha", "Beta", "Amazon ID1", "Amazon ID2"):
            saveMovement(self.connection, "2024-01-01", "Gasto", description, "1")
        with self.connection:
            self.connection.executemany("UPDATE concept_categories SET category = 'Food' WHERE description = ?",
                                        [("Beta",), ("Amazon ID1",)])
        app = Application(self.root, self.connection)
        def order():
            return [app.conceptsTable.set(item, "description") for item in app.conceptsTable.get_children()]
        self.assertEqual(order(), ["Alpha", "Amazon", "Zulu", "Beta"])
        self.assertIn("Uncategorized: 3", app.conceptsCount.get())
        self.assertEqual(app.groupCategory("Amazon"), "<Multiple>")
        app.conceptsTable.selection_set(app.conceptItems["Alpha"])
        app.selectConcept()
        app.categoryValue.set("Food")
        self.assertTrue(app.saveCategory())
        self.assertEqual(order(), ["Alpha", "Amazon", "Zulu", "Beta"])
        self.assertIn("Uncategorized: 2", app.conceptsCount.get())
        app.conceptsFilter.text.set("Amazon")
        self.assertIn("Uncategorized: 2", app.conceptsCount.get())
        app.conceptsFilter.text.set("")
        app.refresh()
        self.assertEqual(order(), ["Amazon", "Zulu", "Alpha", "Beta"])

    def testCopyPasteCategoriesAndConcepts(self):
        for description in ("Amazon ID1", "Amazon ID2", "Other"):
            saveMovement(self.connection, "2024-01-01", "Gasto", description, "1")
        with self.connection:
            self.connection.execute("INSERT INTO concepts (name) VALUES ('Food')")
        app = Application(self.root, self.connection)
        self.root.deiconify()
        app.tabs.select(app.uniqueFrame)
        self.root.update()
        item = app.conceptItems["Amazon"]
        app.conceptsTable.selection_set(item)
        app.selectConcept()
        app.conceptsTable.focus_force()
        self.root.update()
        with patch.object(self.root, "clipboard_clear"), patch.object(self.root, "clipboard_append") as copied:
            app.conceptsTable.event_generate("<<Copy>>")
        copied.assert_called_once_with("Concept\tCategory\nAmazon\t")
        x, y, width, height = app.conceptsTable.bbox(item, "category")
        app.conceptsTable.event_generate("<Button-1>", x=x + width // 2, y=y + height // 2)
        self.root.update()
        self.assertTrue(app.categoryEntry.winfo_ismapped())
        app.categoryEntry.focus_force()
        self.root.update()
        with patch.object(self.root, "clipboard_get", return_value="food\n"):
            app.categoryEntry.event_generate("<<Paste>>")
        self.assertEqual(dict(self.connection.execute("SELECT description, category FROM concept_categories")), {
            "Amazon ID1": "Food", "Amazon ID2": "Food", "Other": "",
        })
        app.tabs.select(app.categoriesFrame)
        self.root.update()
        food = next(item for item in app.availableConcepts.get_children() if app.availableConcepts.set(item, "name") == "Food")
        app.availableConcepts.selection_set(food)
        app.availableConcepts.focus_force()
        self.root.update()
        with patch.object(self.root, "clipboard_clear"), patch.object(self.root, "clipboard_append") as copied:
            app.availableConcepts.event_generate("<<Copy>>")
        copied.assert_called_once_with(
            "Category\tMerged into\tTotal\tMean\t"
            "Name1 (From beginning - Until the end)\n"
            "Food\tFood\t0,00 €\t0,00 €\t")
        with patch.object(self.root, "clipboard_get", return_value="Travel\nWork\n"):
            app.availableConcepts.event_generate("<<Paste>>")
        self.assertEqual(
            {name for name, in self.connection.execute("SELECT name FROM concepts")},
            set(DEFAULT_CATEGORIES) | {"Food", "Travel", "Work"})
        with patch.object(self.root, "clipboard_get", return_value="New\nFOOD"), patch("Expenses.messagebox.showerror") as error:
            app.availableConcepts.event_generate("<<Paste>>")
        error.assert_called_once()
        self.assertIsNone(self.connection.execute("SELECT name FROM concepts WHERE name = 'New'").fetchone())
        app.tabs.select(app.uniqueFrame)
        self.root.update()
        app.conceptsTable.selection_set(app.conceptItems["Other"])
        app.conceptsTable.focus_force()
        self.root.update()
        with patch.object(self.root, "clipboard_get", return_value="Travel\nWork"), patch("Expenses.messagebox.showerror") as error:
            app.conceptsTable.event_generate("<<Paste>>")
        error.assert_called_once()
        self.assertEqual(self.connection.execute("SELECT category FROM concept_categories WHERE description = 'Other'").fetchone(), ("",))
        with patch.object(self.root, "clipboard_get", return_value="Travel"):
            app.conceptsTable.event_generate("<<Paste>>")
        self.assertEqual(self.connection.execute("SELECT category FROM concept_categories WHERE description = 'Other'").fetchone(), ("Travel",))

    def testMenu(self):
        app = Application(self.root, self.connection)
        menu = self.root.nametowidget(self.root["menu"])
        fileMenu = menu.nametowidget(menu.entrycget(0, "menu"))
        self.assertEqual([
            fileMenu.entrycget(index, "label")
            for index in range(fileMenu.index("end") + 1)
            if fileMenu.type(index) != "separator"],
            ["Clear", "New", "Open...", "Close", "Save", "Save all",
             "Save As...",
             "Add", "Import", "Export"])
        self.assertTrue(
            all(label not in ("Add ▶", "Import ▶")
                for label in (
                    fileMenu.entrycget(index, "label")
                    for index in range(fileMenu.index("end") + 1)
                    if fileMenu.type(index) != "separator")))
        importPosition = next(
            index for index in range(fileMenu.index("end") + 1)
            if fileMenu.type(index) != "separator"
            and fileMenu.entrycget(index, "label") == "Import")
        importMenu = fileMenu.nametowidget(
            fileMenu.entrycget(importPosition, "menu"))
        self.assertEqual(
            [importMenu.entrycget(i, "label") for i in range(2)],
            ["Movements", "ConceptsCategory"])
        movementMenu = importMenu.nametowidget(
            importMenu.entrycget(0, "menu"))
        self.assertEqual(
            [movementMenu.entrycget(i, "label") for i in range(2)],
            ["From file", "From bank connection"])
        with patch("Expenses.GenericView") as generic:
            movementMenu.invoke(0)
            generic.assert_called_once()
        editMenu = menu.nametowidget(menu.entrycget(1, "menu"))
        self.assertEqual(
            [editMenu.entrycget(i, "label")
             for i in range(editMenu.index("end") + 1)
             if editMenu.type(i) != "separator"],
            ["Undo", "Redo", "Concepts Category table..."])
        toolMenu = menu.nametowidget(menu.entrycget(3, "menu"))
        self.assertEqual(
            [toolMenu.entrycget(index, "label") for index in range(5)],
            ["Merge Database...", "Compare Database...",
             "Compare Database Categories...",
             "Split Database Movement...", "Find Internal Transfers..."])
        with patch("Expenses.BankComparisonView") as comparison, \
                patch("Expenses.MovementDecompositionView") as split, \
                patch("Expenses.DatabaseMergeView") as merge, \
                patch("Expenses.TransferPairsView") as transfers:
            for index in range(5): toolMenu.invoke(index)
            merge.assert_called_once()
            comparison.assert_called_once()
            split.assert_called_once()
            transfers.assert_called_once()
        with patch("Expenses.ConceptRulesView") as rules:
            app.openConceptRules()
            rules.assert_called_once()
        settingsMenu = menu.nametowidget(menu.entrycget(2, "menu"))
        self.assertEqual([settingsMenu.entrycget(index, "label") for index in (4, 5, 6, 7, 9, 10, 11)],
                         ["Alternate row colors", "Category color in text", "Category color in cell",
                          "Column borders", "Auto-adjust columns: Auto", "Auto-adjust columns: On",
                          "Auto-adjust columns: Off"])

    def testAddToDatabaseMenusOpenSelectedImportSource(self):
        app = Application(self.root, self.connection)
        menu = self.root.nametowidget(self.root["menu"])
        menus = {
            menu.entrycget(index, "label"):
                menu.nametowidget(menu.entrycget(index, "menu"))
            for index in range(menu.index("end") + 1)}
        labels = []
        with patch("Expenses.DatabaseMergeView") as merge:
            parent = menus["File"]
            position = next(
                index for index in range(parent.index("end") + 1)
                if parent.type(index) != "separator"
                and parent.entrycget(index, "label") == "Add")
            sourceMenu = parent.nametowidget(
                parent.entrycget(position, "menu"))
            labels.extend([
                sourceMenu.entrycget(index, "label")
                for index in range(sourceMenu.index("end") + 1)
                if sourceMenu.type(index) != "separator"])
            movementMenu = sourceMenu.nametowidget(
                sourceMenu.entrycget(0, "menu"))
            movementLabels = [
                movementMenu.entrycget(index, "label")
                for index in range(movementMenu.index("end") + 1)]
            movementMenu.invoke(0)
            toolLabels = [
                menus["Tools"].entrycget(index, "label")
                for index in range(menus["Tools"].index("end") + 1)
                if menus["Tools"].type(index) != "separator"]
        self.assertEqual(
            labels,
            ["Movements", "ConceptsCategory"])
        self.assertEqual(
            movementLabels,
            ["From file...", "From bank connection..."])
        self.assertNotIn("Add", toolLabels)
        self.assertEqual(
            [call.kwargs["initialSource"]
             for call in merge.call_args_list],
            ["file"])
        with patch("showDatabaseMerge.GenericView") as generic:
            view = DatabaseMergeView(
                self.root, self.connection, lambda: None,
                initialSource="file")
            view.window.update()
            generic.return_value.window.after_idle.call_args.args[0]()
            generic.return_value.loadTableFile.assert_called_once_with()
            view.close()

    def testGenericFilePickerHandlesTkError(self):
        view = GenericView(
            self.root, lambda: self.connection, lambda: None)
        with patch(
                "showGeneric.filedialog.askopenfilename",
                side_effect=tk.TclError("Error no especificado")), \
                patch("showGeneric.messagebox.showerror") as error:
            view.loadTableFile()
        error.assert_called_once()
        view.window.destroy()

    def testBankSelectorStartsWithCaixaBank(self):
        with patch.object(BankConnectionView, "load"):
            view = BankConnectionView(self.root, Mock())
        self.assertEqual(view.institution.get(), "CaixaBank")
        self.assertIn(
            "CaixaBank", view.institutionPicker.cget("values"))
        self.assertEqual(
            view.provider.get(), view.enableProvider)
        self.assertIn("Enable Banking", view.status.get())
        with patch.object(view.window, "clipboard_clear"), \
                patch.object(view.window, "clipboard_append") as copied:
            view.copyCallback()
        copied.assert_called_once_with(
            "http://127.0.0.1:8765/callback")
        view.provider.set(view.goCardlessProvider)
        view.changeProvider()
        self.assertEqual(
            str(view.loadKeyButton.cget("state")), "disabled")
        view.window.destroy()

    def testAddToDatabaseWritesDirectlyWithoutCreatingCopy(self):
        view = DatabaseMergeView(
            self.root, self.connection, lambda: None,
            initialSource="clipboard")
        view.preview([
            (10, "2024-01-17", "Gasto", "Coffee", 500, "")])
        with patch(
                "showDatabaseMerge.messagebox.askyesno",
                return_value=True), patch(
                "showDatabaseMerge.filedialog.asksaveasfilename") as save:
            view.apply()
        save.assert_not_called()
        self.assertEqual(
            [movement[3] for movement in getMovements(self.connection)],
            ["Coffee"])

    def testAddCategoryDialog(self):
        self.connection.execute("DELETE FROM concepts")
        self.connection.execute("INSERT INTO concepts (name) VALUES ('CUSTOM')")
        app = Application(self.root, self.connection)
        controls = app.categoriesFrame.tabControls
        button = next(child for child in controls.winfo_children()
                      if isinstance(child, ttk.Button) and child.cget("text") == "Add Category")
        with patch("Expenses.simpledialog.askstring", return_value="  Travel  ") as dialog:
            button.invoke()
        dialog.assert_called_once_with("Add Category", "Category name:", parent=self.root)
        names = {row[0] for row in self.connection.execute("SELECT name FROM concepts")}
        self.assertEqual(names, {"CUSTOM", "Travel"})
        self.assertIn("Travel", [app.availableConcepts.set(item, "name")
                                 for item in app.availableConcepts.get_children()])
        with patch("Expenses.simpledialog.askstring", return_value=None):
            button.invoke()
        with patch("Expenses.simpledialog.askstring", return_value="travel"), patch(
                "Expenses.messagebox.showerror") as error:
            button.invoke()
        error.assert_called_once()
        with patch("Expenses.simpledialog.askstring", return_value="  "), patch(
                "Expenses.messagebox.showerror") as error:
            button.invoke()
        error.assert_called_once()
        self.assertIn("__new", app.availableConcepts.get_children())
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM concepts").fetchone()[0], 2)

    def testAddNamedBudgetDialog(self):
        app = Application(self.root, self.connection)
        controls = app.categoriesFrame.tabControls
        button = next(child for child in controls.winfo_children()
                      if isinstance(child, ttk.Button) and child.cget("text") == "Add Budget")
        button.invoke()
        window = next(child for child in self.root.winfo_children()
                      if isinstance(child, tk.Toplevel) and child.title() == "Add Budget")
        frame = next(child for child in window.winfo_children() if isinstance(child, ttk.Frame))
        name, start, end = [child for child in frame.winfo_children() if isinstance(child, ttk.Entry)]
        self.assertEqual((name.get(), start.get(), end.get()),
                         ("Name2", date.today().replace(day=1).isoformat(),
                          "Until the end"))
        self.assertFalse(any(
            isinstance(child, ttk.Combobox)
            for child in frame.winfo_children()))
        buttons = next(child for child in frame.winfo_children()
                       if isinstance(child, ttk.Frame) and child.grid_info()["row"] == 7)
        add = next(child for child in buttons.winfo_children() if child.cget("text") == "Add")
        self.root.update()
        self.assertGreaterEqual(window.winfo_height(), window.winfo_reqheight())
        self.assertLessEqual(buttons.winfo_rooty() + buttons.winfo_height(),
                             window.winfo_rooty() + window.winfo_height())
        calendarButton = next(child for child in frame.winfo_children()
                              if isinstance(child, ttk.Button) and child.grid_info()["row"] == 3)
        calendarButton.invoke()
        calendarWindow = next(child for child in window.winfo_children()
                              if isinstance(child, tk.Toplevel) and child.title() == "Choose date")
        calendarFrame = next(child for child in calendarWindow.winfo_children() if isinstance(child, ttk.Frame))
        dayFrame = next(child for child in calendarFrame.winfo_children()
                        if isinstance(child, ttk.Frame) and child.grid_info()["row"] == 1)
        next(child for child in dayFrame.winfo_children()
             if isinstance(child, ttk.Button) and child.cget("text") == "15").invoke()
        self.assertEqual(start.get(), date.today().replace(day=15).isoformat())
        endCalendar = next(child for child in frame.winfo_children()
                           if isinstance(child, ttk.Button) and child.grid_info()["row"] == 5)
        endCalendar.invoke()
        calendarWindow = next(child for child in window.winfo_children()
                              if isinstance(child, tk.Toplevel) and child.title() == "Choose date")
        calendarFrame = next(child for child in calendarWindow.winfo_children() if isinstance(child, ttk.Frame))
        header = next(child for child in calendarFrame.winfo_children()
                      if isinstance(child, ttk.Frame) and child.grid_info()["row"] == 0)
        monthLabel = next(child for child in header.winfo_children() if isinstance(child, ttk.Label))
        currentMonth = monthLabel.cget("text")
        next(child for child in header.winfo_children() if child.cget("text") == ">").invoke()
        self.assertNotEqual(monthLabel.cget("text"), currentMonth)
        footer = next(child for child in calendarFrame.winfo_children()
                      if isinstance(child, ttk.Frame) and child.grid_info()["row"] == 2)
        next(
            child for child in footer.winfo_children()
            if child.cget("text") == "Until the end").invoke()
        self.assertEqual(end.get(), "Until the end")
        name.delete(0, "end")
        start.delete(0, "end")
        end.delete(0, "end")
        start.insert(0, "2026-01-01")
        end.insert(0, "2026-12-31")
        with patch("Expenses.messagebox.showerror") as error:
            add.invoke()
        error.assert_called_once()
        self.assertTrue(window.winfo_exists())
        name.insert(0, "  Annual  ")
        add.invoke()
        self.assertFalse(window.winfo_exists())
        period = self.connection.execute(
            "SELECT id FROM category_budget_periods WHERE name = 'Annual'").fetchone()[0]
        self.assertTrue(app.availableConcepts.heading(
            f"budget{period}", "text").startswith("Annual (2026-01-01 - 2026-12-31)"))
        self.assertEqual(self.connection.execute(
            "SELECT startDate, endDate FROM category_budget_periods WHERE name = 'Name1'").fetchone(),
            (None, "2025-12-31"))
        with patch("Expenses.messagebox.askyesno", return_value=True):
            self.assertTrue(app.saveBudgetPeriod("2026-07-01", "Never", name="Later"))
        self.assertEqual(self.connection.execute(
            "SELECT startDate, endDate FROM category_budget_periods WHERE id = ?", (period,)).fetchone(),
            ("2026-01-01", "2026-06-30"))
        with patch("Expenses.messagebox.askyesno", return_value=False) as warning:
            self.assertFalse(app.saveBudgetPeriod("2026-03-01", "Never", name="Overlap"))
        warning.assert_called_once()
        button.invoke()
        window = next(child for child in self.root.winfo_children()
                      if isinstance(child, tk.Toplevel) and child.title() == "Add Budget")
        frame = next(child for child in window.winfo_children() if isinstance(child, ttk.Frame))
        name = next(child for child in frame.winfo_children() if isinstance(child, ttk.Entry))
        self.assertEqual(name.get(), "Name2")
        window.destroy()
        app.refresh()
        self.assertTrue(app.availableConcepts.heading(
            f"budget{period}", "text").startswith("Annual (2026-01-01 - 2026-06-30)"))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "budgets.sqlite3"
            copy = sqlite3.connect(path)
            self.connection.backup(copy)
            copy.close()
            reopened = openDatabase(path)
            self.assertEqual(reopened.execute(
                "SELECT name, startDate, endDate FROM category_budget_periods WHERE id = ?",
                (period,)).fetchone(), ("Annual", "2026-01-01", "2026-06-30"))
            self.assertEqual(reopened.execute(
                "SELECT COUNT(*) FROM category_budget_periods WHERE startDate IS NULL AND endDate IS NULL").fetchone()[0], 0)
            reopened.close()

    def testBudgetPeriodFailureKeepsPreviousDates(self):
        app = Application(self.root, self.connection)
        self.connection.execute(
            "CREATE TRIGGER reject_budget BEFORE INSERT ON category_budget_periods "
            "BEGIN SELECT RAISE(ABORT, 'rejected'); END")
        with patch("Expenses.messagebox.showerror") as error:
            self.assertFalse(app.saveBudgetPeriod("2026-01-01", "Never", name="New"))
        error.assert_called_once()
        self.assertEqual(self.connection.execute(
            "SELECT startDate, endDate FROM category_budget_periods").fetchall(), [(None, None)])

    def testEditExistingBudgetFromHeader(self):
        app = Application(self.root, self.connection)
        periodId = self.connection.execute("SELECT id FROM category_budget_periods").fetchone()[0]
        self.connection.execute(
            "INSERT INTO category_budgets (category, budgetPeriodId, cents) VALUES ('COMIDA', ?, 1234)",
            (periodId,))
        self.assertTrue(app.saveBudgetPeriod("2026-07-01", "Never", name="Following"))
        table = app.availableConcepts
        with patch.object(table, "identify_region", return_value="heading"), \
                patch.object(table, "identify_column", return_value="#5"), \
                patch.object(table, "column", return_value=f"budget{periodId}"), \
                patch("Expenses.tk.Menu") as menu:
            app.showCategoryMenu(SimpleNamespace(x=1, y=1, x_root=1, y_root=1))
            command = next(call.kwargs["command"] for call in menu.return_value.add_command.call_args_list
                           if call.kwargs["label"] == "Edit Budget...")
        command()
        window = next(child for child in self.root.winfo_children()
                      if isinstance(child, tk.Toplevel) and child.title() == "Edit Budget")
        frame = next(child for child in window.winfo_children() if isinstance(child, ttk.Frame))
        name, start, end = [child for child in frame.winfo_children() if isinstance(child, ttk.Entry)]
        self.assertEqual(
            (name.get(), start.get(), end.get()),
            ("Name1", "From beginning", "Until the end"))
        neverButtons = [
            child for child in frame.winfo_children()
            if isinstance(child, ttk.Radiobutton)
            and child.cget("text") in (
                "From beginning", "Until the end")]
        self.assertEqual(len(neverButtons), 2)
        name.delete(0, "end")
        name.insert(0, "Household")
        start.delete(0, "end")
        start.insert(0, "2020-01-01")
        buttons = next(child for child in frame.winfo_children() if isinstance(child, ttk.Frame))
        next(child for child in buttons.winfo_children() if child.cget("text") == "Save").invoke()
        self.assertFalse(window.winfo_exists())
        self.assertEqual(self.connection.execute(
            "SELECT name, startDate, endDate FROM category_budget_periods WHERE id = ?", (periodId,)).fetchone(),
            ("Household", "2020-01-01", "2026-06-30"))
        self.assertEqual(self.connection.execute(
            "SELECT cents FROM category_budgets WHERE category = 'COMIDA' AND budgetPeriodId = ?",
            (periodId,)).fetchone(), (1234,))
        self.assertTrue(table.heading(
            f"budget{periodId}", "text").startswith(
                "Budget Household (2020-01-01 - 2026-06-30)"))
        with patch("Expenses.messagebox.askyesno", return_value=False) as warning:
            self.assertFalse(app.saveBudgetPeriod("2020-01-01", "2027-01-01", name="Household", periodId=periodId))
        warning.assert_called_once()
        self.assertEqual(self.connection.execute(
            "SELECT endDate FROM category_budget_periods WHERE id = ?", (periodId,)).fetchone(), ("2026-06-30",))

    def testDeleteBudgetFromMenuAndSelector(self):
        app = Application(self.root, self.connection)
        first = self.connection.execute("SELECT id FROM category_budget_periods").fetchone()[0]
        self.assertTrue(app.saveBudgetPeriod("2026-07-01", "Never", name="Following"))
        following = self.connection.execute(
            "SELECT id FROM category_budget_periods WHERE name = 'Following'").fetchone()[0]
        with self.connection:
            self.connection.executemany(
                "INSERT INTO category_budgets (category, budgetPeriodId, cents) VALUES (?, ?, ?)",
                [("COMIDA", first, 1234), ("COMIDA", following, 5678)])
        saveMovement(self.connection, "2026-01-10", "Gasto", "Keep movement", "10")
        table = app.availableConcepts
        with patch.object(table, "identify_region", return_value="heading"), \
                patch.object(table, "identify_column", return_value="#6"), \
                patch.object(table, "column", return_value=f"budget{following}"), \
                patch("Expenses.tk.Menu") as menu:
            app.showCategoryMenu(SimpleNamespace(x=1, y=1, x_root=1, y_root=1))
            delete = next(call.kwargs["command"] for call in menu.return_value.add_command.call_args_list
                          if call.kwargs["label"] == "Delete Budget...")
        with patch("Expenses.messagebox.askyesno", return_value=False):
            delete()
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM category_budget_periods").fetchone(), (2,))
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM category_budgets").fetchone(), (2,))
        with patch("Expenses.messagebox.askyesno", return_value=True):
            delete()
        self.assertEqual(self.connection.execute(
            "SELECT id, endDate, autoEnd FROM category_budget_periods").fetchall(), [(first, None, 1)])
        self.assertEqual(self.connection.execute(
            "SELECT budgetPeriodId, cents FROM category_budgets").fetchall(), [(first, 1234)])
        button = next(child for child in app.categoriesFrame.tabControls.winfo_children()
                      if isinstance(child, ttk.Button) and child.cget("text") == "Delete Budget")
        button.invoke()
        window = next(child for child in self.root.winfo_children()
                      if isinstance(child, tk.Toplevel) and child.title() == "Delete Budget")
        frame = next(child for child in window.winfo_children() if isinstance(child, ttk.Frame))
        selector = next(child for child in frame.winfo_children() if isinstance(child, ttk.Combobox))
        buttons = next(child for child in frame.winfo_children() if isinstance(child, ttk.Frame))
        deleteButton = next(child for child in buttons.winfo_children() if child.cget("text") == "Delete")
        with patch("Expenses.messagebox.showerror") as error:
            deleteButton.invoke()
        error.assert_called_once()
        selector.current(0)
        with self.connection:
            self.connection.execute(
                "CREATE TRIGGER reject_delete_budget BEFORE DELETE ON category_budget_periods "
                "BEGIN SELECT RAISE(ABORT, 'rejected'); END")
        with patch("Expenses.messagebox.askyesno", return_value=True), patch("Expenses.messagebox.showerror") as error:
            deleteButton.invoke()
        error.assert_called_once()
        self.assertTrue(window.winfo_exists())
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM category_budgets").fetchone(), (1,))
        with self.connection: self.connection.execute("DROP TRIGGER reject_delete_budget")
        with patch("Expenses.messagebox.askyesno", return_value=True):
            deleteButton.invoke()
        self.assertFalse(window.winfo_exists())
        self.assertEqual(app.budgetPeriods, [])
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM category_budgets").fetchone(), (0,))
        self.assertEqual(self.connection.execute(
            "SELECT description FROM movements WHERE description = 'Keep movement'").fetchone(), ("Keep movement",))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "empty-budgets.sqlite3"
            copy = sqlite3.connect(path)
            self.connection.backup(copy)
            copy.close()
            reopened = openDatabase(path)
            self.assertEqual(reopened.execute("SELECT COUNT(*) FROM category_budget_periods").fetchone(), (0,))
            reopened.close()
        self.assertTrue(app.saveBudgetPeriod("2027-01-01", "Never", name="New"))
        self.assertEqual(self.connection.execute(
            "SELECT name FROM category_budget_periods").fetchall(), [("New",)])

    def testAutomaticBudgetEndFollowsNextBudgetAfterReopen(self):
        app = Application(self.root, self.connection)
        self.assertTrue(app.saveBudgetPeriod("2026-07-01", "Never", name="Later"))
        self.assertTrue(app.saveBudgetPeriod("2026-03-01", "Never", name="Middle"))
        later = self.connection.execute("SELECT id FROM category_budget_periods WHERE name = 'Later'").fetchone()[0]
        self.assertEqual(self.connection.execute(
            "SELECT name, endDate, autoEnd FROM category_budget_periods ORDER BY id").fetchall(),
            [("Name1", "2026-02-28", 1), ("Later", None, 1), ("Middle", "2026-06-30", 1)])
        self.assertTrue(app.saveBudgetPeriod("2026-10-01", "Never", name="Later", periodId=later))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "automatic.sqlite3"
            copy = sqlite3.connect(path)
            self.connection.backup(copy)
            copy.close()
            reopened = openDatabase(path)
            self.assertEqual(reopened.execute(
                "SELECT endDate, autoEnd FROM category_budget_periods WHERE name = 'Middle'").fetchone(),
                ("2026-09-30", 1))
            reopened.close()
        window = app.openBudgetPeriodDialog()
        frame = next(child for child in window.winfo_children() if isinstance(child, ttk.Frame))
        entries = [child for child in frame.winfo_children() if isinstance(child, ttk.Entry)]
        neighbors = next(child for child in frame.winfo_children()
                         if isinstance(child, ttk.Frame) and child.grid_info()["row"] == 6)
        previous, following = [child for child in neighbors.winfo_children() if isinstance(child, ttk.Combobox)]
        following.current(next(index for index, value in enumerate(following.cget("values")) if value.startswith("Later ")))
        following.event_generate("<<ComboboxSelected>>")
        self.assertIn("Middle", previous.get())
        self.assertLess("2026-03-01", entries[1].get())
        self.assertLess(entries[1].get(), "2026-10-01")
        self.assertEqual(entries[2].get(), "Until the end")
        window.destroy()
        with patch("Expenses.messagebox.askyesno", return_value=True) as warning:
            self.assertTrue(app.saveBudgetPeriod("2026-04-01", "Never", name="Later", periodId=later))
        warning.assert_called_once()
        self.assertEqual(self.connection.execute(
            "SELECT endDate FROM category_budget_periods WHERE name = 'Middle'").fetchone(), ("2026-03-31",))

    def testOverlappingBudgetEditsPreserveAmountsAndRollback(self):
        app = Application(self.root, self.connection)
        old = self.connection.execute("SELECT id FROM category_budget_periods").fetchone()[0]
        with self.connection:
            self.connection.execute(
                "UPDATE category_budget_periods SET startDate = '2026-01-01', endDate = '2026-12-31', autoEnd = 0")
            self.connection.execute(
                "INSERT INTO category_budgets (category, budgetPeriodId, cents) VALUES ('COMIDA', ?, 1234)", (old,))
        self.assertTrue(app.saveBudgetPeriod("2027-01-01", "Never", name="Target"))
        target = self.connection.execute("SELECT id FROM category_budget_periods WHERE name = 'Target'").fetchone()[0]
        query = "SELECT id, startDate, endDate, name, autoEnd FROM category_budget_periods ORDER BY id"
        before = self.connection.execute(query).fetchall()
        with patch("Expenses.messagebox.askyesno", return_value=False):
            self.assertFalse(app.saveBudgetPeriod("2026-04-01", "2026-06-30", name="Target", periodId=target))
        self.assertEqual(self.connection.execute(query).fetchall(), before)
        with self.connection:
            self.connection.execute(
                "CREATE TRIGGER reject_split BEFORE INSERT ON category_budget_periods "
                "BEGIN SELECT RAISE(ABORT, 'rejected'); END")
        with patch("Expenses.messagebox.askyesno", return_value=True), patch("Expenses.messagebox.showerror") as error:
            self.assertFalse(app.saveBudgetPeriod("2026-04-01", "2026-06-30", name="Target", periodId=target))
        error.assert_called_once()
        self.assertEqual(self.connection.execute(query).fetchall(), before)
        with self.connection: self.connection.execute("DROP TRIGGER reject_split")
        with patch("Expenses.messagebox.askyesno", return_value=True):
            self.assertTrue(app.saveBudgetPeriod("2026-04-01", "2026-06-30", name="Target", periodId=target))
        self.assertEqual(self.connection.execute(
            "SELECT p.startDate, p.endDate, b.cents FROM category_budget_periods p "
            "JOIN category_budgets b ON b.budgetPeriodId = p.id WHERE p.name = 'Name1' ORDER BY p.startDate").fetchall(),
            [("2026-01-01", "2026-03-31", 1234), ("2026-07-01", "2026-12-31", 1234)])
        with patch("Expenses.messagebox.askyesno", return_value=True):
            self.assertTrue(app.saveBudgetPeriod("2026-01-01", "2026-09-30", name="Target", periodId=target))
        kept = self.connection.execute(
            "SELECT p.startDate, p.endDate, b.cents FROM category_budget_periods p "
            "JOIN category_budgets b ON b.budgetPeriodId = p.id WHERE p.name = 'Name1' ORDER BY p.startDate").fetchall()
        self.assertEqual(len(kept), 2)
        self.assertTrue(all(start > "2026-09-30" and cents == 1234 for start, end, cents in kept))
        self.assertLess(kept[0][1], kept[1][0])

    def testMonthlyHighlightsBudgetPerCategory(self):
        for day, amount in (("2024-01-10", "11"), ("2024-02-10", "11"), ("2024-03-10", "10")):
            saveMovement(self.connection, day, "Gasto", "Food market", amount)
        self.connection.execute(
            "UPDATE concept_categories SET category = 'COMIDA' WHERE description = 'Food market'")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        app.tabs.select(app.monthlyFrame)
        self.root.deiconify()
        self.root.update()
        view = app.monthlyTable
        periodId = self.connection.execute(
            "SELECT id FROM category_budget_periods WHERE startDate IS NULL").fetchone()[0]
        categoryItem = next(item for item in app.availableConcepts.get_children()
                            if app.availableConcepts.set(item, "name") == "COMIDA")
        app.budgetEdit = (categoryItem, periodId, self.connection)
        app.budgetValue.set("10")
        app.budgetEditor.place(x=0, y=0, width=100, height=20)
        self.assertTrue(app.finishCategoryBudget())
        with self.connection:
            self.connection.execute("INSERT INTO concepts (name) VALUES ('IDLE')")
            self.connection.execute(
                "INSERT INTO category_budgets (category, budgetPeriodId, cents) VALUES ('IDLE', ?, 500)",
                (periodId,))
        app.refresh()
        column = next(column for column, category in view.columnKinds.items() if category == "COMIDA")
        january = next(item for item, period in view.rowKinds.items() if period == "2024-01")
        cell = view.budgetHighlights.cells[(january, column)]
        self.assertEqual(cell.winfo_manager(), "place")
        self.assertEqual(cell.cget("text"), view.table.set(january, column))
        with self.connection:
            self.connection.execute(
                "UPDATE category_budgets SET cents = 2000 WHERE category = 'COMIDA' AND budgetPeriodId = ?",
                (periodId,))
        app.refresh()
        self.assertEqual(cell.winfo_manager(), "")
        with self.connection:
            self.connection.execute(
                "UPDATE category_budgets SET cents = 1000 WHERE category = 'COMIDA' AND budgetPeriodId = ?",
                (periodId,))
        app.refresh()
        self.assertEqual(cell.winfo_manager(), "place")
        self.root.update()
        column = next(column for column, category in view.columnKinds.items() if category == "COMIDA")
        items = {period: item for item, period in view.rowKinds.items()}
        cells = view.budgetHighlights.cells
        self.assertTrue(cells[(items["2024-01"], column)].winfo_ismapped())
        self.assertEqual(cells[(items["2024-01"], column)].cget("foreground"), "#c86b6b")
        view.table.selection_set(items["2024-01"])
        view.budgetHighlights.draw()
        selectedCell = cells[(items["2024-01"], column)]
        self.assertTrue(selectedCell.winfo_ismapped())
        self.assertEqual(
            selectedCell.cget("foreground"), "#c86b6b")
        self.assertNotEqual(
            selectedCell.cget("background"),
            ttk.Style(view.table).lookup(
                "Treeview", "background", ("selected",)))
        cells[(items["2024-01"], column)].event_generate("<Motion>", x=5, y=5)
        self.root.update()
        self.assertEqual(view.budgetHighlights.tooltipLabel.cget("text"),
                         "Budget: 10,00 €\nSpent: 11,00 €\nRemaining: -1,00 €\nUsed: 110.0%")
        x, y, width, height = view.table.bbox(items["2024-03"], column)
        view.table.event_generate("<Motion>", x=x + width // 2, y=y + height // 2)
        self.root.update()
        self.assertIn("Remaining: 0,00 €\nUsed: 100.0%", view.budgetHighlights.tooltipLabel.cget("text"))
        self.assertEqual(view.budgetCellDetails(items["2024-01"], "expenses"), (1100, 1500))

        view.budgetHighlights.hideDetails()
        self.assertNotIn((items["2024-03"], column), cells)
        view.groupCountText.set("3")
        view.applyGrouping()
        self.root.update()
        item = next(item for item, period in view.rowKinds.items() if period == "2024-01 - 2024-03")
        column = next(column for column, category in view.columnKinds.items() if category == "COMIDA")
        self.assertEqual(view.budgetLimits[("2024-01 - 2024-03", "COMIDA")], 3000)
        self.assertTrue(cells[(item, column)].winfo_ismapped())
        cells[(item, column)].event_generate("<Motion>", x=5, y=5)
        self.root.update()
        self.assertEqual(view.budgetHighlights.tooltipLabel.cget("text"),
                         "Budget: 30,00 €\nSpent: 32,00 €\nRemaining: -2,00 €\nUsed: 106.7%")
        self.assertEqual(view.budgetCellDetails(item, "expenses"), (3200, 4500))
        view.monthsInRowsOption.invoke()
        self.root.update()
        item = next(item for item in view.categoryRowIds if view.rowKinds[item] == "COMIDA")
        column = next(column for column, period in view.columnKinds.items() if period == "2024-01 - 2024-03")
        cell = cells[(item, column)]
        self.assertTrue(cell.winfo_ismapped())
        cell.event_generate("<Motion>", x=5, y=5)
        self.root.update()
        self.assertIn("Remaining: -2,00 €", view.budgetHighlights.tooltipLabel.cget("text"))
        view.budgetLimits[("2024-01 - 2024-03", "COMIDA")] = 0
        cell.event_generate("<Motion>", x=5, y=5)
        self.root.update()
        self.assertIn("Budget: 0,00 €\nSpent: 32,00 €\nRemaining: -32,00 €\nUsed: N/A",
                      view.budgetHighlights.tooltipLabel.cget("text"))
        view.budgetLimits.pop(("2024-01 - 2024-03", "COMIDA"))
        cell.event_generate("<Motion>", x=5, y=5)
        self.root.update()
        self.assertIn("Budget: Not set\nSpent: 32,00 €\nRemaining: N/A\nUsed: N/A",
                      view.budgetHighlights.tooltipLabel.cget("text"))
        with patch.object(view, "onCategoryMovements") as openMovements:
            view.budgetHighlights.openMovements(SimpleNamespace(x=1, y=1), cell)
        openMovements.assert_called_once_with("2024-01 - 2024-03", "COMIDA", {"COMIDA"})

    def testExpenseMonthLabelShowsSpentAndBudgetTotals(self):
        chart = ExpenseCategoryChart(self.root)
        chart.displayRows = [
            ("2026-01", {"Food": 750, "Home": 250})]
        chart.displayCategories = ["Food", "Home"]
        chart.budgetLimits = {
            ("2026-01", "Food"): 1000,
            ("2026-01", "Home"): 500}
        self.assertEqual(
            chart.monthTooltipText("2026-01"),
            "2026-01\nSpent: 10,00 €")
        chart.showBudget.set(True)
        self.assertEqual(
            chart.monthTooltipText("2026-01"),
            "2026-01\nSpent: 10,00 €\nBudget: 15,00 €"
            "\nRemaining: 5,00 €\nUsed: 66.7%")
        chart.budgetLimits = {
            ("2026-01", "Food"): Fraction(1001, 3),
            ("2026-01", "Home"): Fraction(503, 2)}
        self.assertEqual(
            chart.monthTooltipText("2026-01"),
            "2026-01\nSpent: 10,00 €\nBudget: 5,85 €"
            "\nRemaining: -4,15 €\nUsed: 170.9%")
        chart.budgetLimits.pop(("2026-01", "Home"))
        self.assertEqual(
            chart.monthTooltipText("2026-01"),
            "2026-01\nSpent: 10,00 €\nBudget: Not set\nRemaining: N/A\nUsed: N/A")

    def testExpenseBudgetUsesMostDaysOfCustomMonth(self):
        saveMovement(self.connection, "2026-10-26", "Gasto", "Objects", "200")
        saveMovement(self.connection, "2026-11-10", "Gasto", "Objects", "141,56")
        with self.connection:
            self.connection.execute("UPDATE concept_categories SET category = 'OBJETOS' WHERE description = 'Objects'")
            old = self.connection.execute("SELECT id FROM category_budget_periods").fetchone()[0]
            self.connection.execute(
                "UPDATE category_budget_periods SET endDate = '2026-10-31', autoEnd = 0 WHERE id = ?", (old,))
            new = self.connection.execute(
                "INSERT INTO category_budget_periods (startDate, name, autoEnd) VALUES ('2026-11-01', 'New', 1)").lastrowid
            self.connection.executemany(
                "INSERT INTO category_budgets (category, budgetPeriodId, cents) VALUES (?, ?, ?)",
                [("OBJETOS", old, 100000), ("OBJETOS", new, 10000),
                 ("OBRA", old, 50000), ("OBRA", new, 5000)])
        app = Application(self.root, self.connection)
        app.monthStartDay = 25
        app.setRecentPeriod(0)
        app.refresh()
        chart = app.expenseCategoryChart
        chart.groupSmall.set(False)
        chart.showBudgetOption.invoke()
        self.root.deiconify()
        self.root.update()
        self.assertEqual(chart.categoryBudget("2026-11", "OBJETOS"), 10000)
        self.assertEqual(chart.categoryBudget("2026-11", "OBRA"), 5000)
        self.assertEqual(app.monthlyTable.budgetLimits[("2026-11", "OBJETOS")], 10000)
        self.assertEqual(chart.monthTooltipText("2026-11"),
                         "2026-11\nSpent: 341,56 €\nBudget: 150,00 €"
                         "\nRemaining: -191,56 €\nUsed: 227.7%")
        bar = next(item for item in chart.chart.find_withtag("category-bar")
                   if chart.barDetails[item][2:] == ("2026-11", "OBJETOS"))
        with patch.object(chart, "barAt", return_value=bar), patch.object(chart, "showTooltip") as tooltip:
            chart.showBarDetails(Mock())
        self.assertIn("Budget: 100,00 €\nSpent: 341,56 €\nRemaining: -241,56 €\nUsed: 341.6%",
                      tooltip.call_args.args[0])

    def testExpenseChartShowsBudgetOutlines(self):
        saveMovement(self.connection, "2024-01-10", "Gasto", "Food", "20")
        saveMovement(self.connection, "2024-01-11", "Gasto", "Rent", "10")
        with self.connection:
            self.connection.executemany(
                "UPDATE concept_categories SET category = ? WHERE description = ?",
                [("COMIDA", "Food"), ("ALQUILER", "Rent")])
            self.connection.execute("UPDATE concepts SET color = '#ff8800' WHERE name = 'COMIDA'")
            period = self.connection.execute(
                "SELECT id FROM category_budget_periods WHERE startDate IS NULL").fetchone()[0]
            self.connection.executemany(
                "INSERT INTO category_budgets (category, budgetPeriodId, cents) VALUES (?, ?, ?)",
                [("COMIDA", period, 2500), ("ALQUILER", period, 500)])
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        chart = app.expenseCategoryChart
        chart.groupSmall.set(False)
        chart.mode.set("columns")
        app.monthlyTabs.select(chart)
        self.root.deiconify()
        self.root.update()
        chart.showBudgetOption.invoke()
        self.root.update()
        self.assertEqual(
            chart.budgetSummary.get(),
            "30,00 € / 30,00 € (budget)")
        originalBudgetLimits = chart.budgetLimits
        chart.budgetLimits = {
            ("2024-01", "COMIDA"): Fraction(2501, 2),
            ("2024-01", "ALQUILER"): Fraction(501, 2)}
        chart.drawChart()
        self.assertEqual(
            chart.budgetSummary.get(),
            "30,00 € / 15,01 € (budget)")
        chart.budgetLimits = originalBudgetLimits
        chart.drawChart()
        self.assertEqual(
            [chart.chart.itemcget(item, "text")
             for item in chart.chart.find_withtag(
                 "budget-percentage")],
            ["100%"])
        bars = {chart.barDetails[item][3]: item for item in chart.chart.find_withtag("category-bar")}
        outlines = {chart.barDetails[item][3]: item for item in chart.chart.find_withtag("budget-outline")}
        self.assertEqual(set(outlines), {"COMIDA", "ALQUILER"})
        for category, ratio in (("COMIDA", 1.25), ("ALQUILER", 0.5)):
            bar = chart.chart.coords(bars[category])
            outline = chart.chart.coords(outlines[category])
            self.assertEqual(chart.chart.itemcget(outlines[category], "fill"), "")
            self.assertNotEqual(chart.chart.itemcget(outlines[category], "outline"), chart.categoryColors[category])
            self.assertAlmostEqual((outline[3] - outline[1]) / (bar[3] - bar[1]), ratio)
        self.assertEqual(len(chart.chart.find_withtag("budget-halo")), 2)
        orange = chart.chart.itemcget(outlines["COMIDA"], "outline")
        red, green, blue = (int(orange[index:index + 2], 16) for index in (1, 3, 5))
        self.assertEqual(red, 255)
        self.assertGreaterEqual(green, 136)
        self.assertLessEqual(blue, 40)
        self.assertEqual(float(chart.chart.itemcget(outlines["COMIDA"], "width")), 1)
        self.assertTrue(all(float(chart.chart.itemcget(item, "width")) <= 3
                            for item in chart.chart.find_withtag("budget-halo")))
        chart.budgetLimits[("2024-01", "COMIDA")] = 2000
        chart.drawChart()
        foodBar = next(item for item in chart.chart.find_withtag("category-bar")
                       if chart.barDetails[item][3] == "COMIDA")
        foodOutline = next(item for item in chart.chart.find_withtag("budget-outline")
                           if chart.barDetails[item][3] == "COMIDA")
        self.assertEqual(chart.chart.coords(foodOutline), chart.chart.coords(foodBar))
        self.assertNotEqual(chart.chart.itemcget(foodOutline, "outline"), chart.chart.itemcget(foodBar, "fill"))
        for item in (foodBar, foodOutline):
            with patch.object(chart, "barAt", return_value=item), patch.object(chart, "showTooltip") as tooltip:
                chart.showBarDetails(Mock())
            self.assertIn("Budget: 20,00 €\nSpent: 20,00 €\nRemaining: 0,00 €\nUsed: 100.0%",
                          tooltip.call_args.args[0])
        chart.mode.set("stacked")
        chart.drawChart()
        self.assertEqual(
            [chart.barDetails[item][3] for item in chart.chart.find_withtag("budget-outline")],
            ["COMIDA", "ALQUILER"])
        chart.showBudgetOption.invoke()
        self.assertFalse(chart.chart.find_withtag("budget-outline"))

    def testBudgetTooltipInsideEmptyOutline(self):
        chart = ExpenseCategoryChart(self.root)
        chart.pack(fill="both", expand=True)
        self.root.geometry("700x400")
        self.root.deiconify()
        chart.groupSmall.set(False)
        chart.showBudget.set(True)
        chart.budgetMonths = ["2024-01"]
        chart.budgetCategories = ["Food", "Idle"]
        chart.budgetLimits = {("2024-01", "Food"): 4000, ("2024-01", "Idle"): 2000}
        chart.setRows([("2024-01", {"Food": 1000})], ["Food", "Idle"])
        self.root.update()

        def hover(x, y):
            event = SimpleNamespace(x=int(x - chart.chart.canvasx(0)), y=int(y - chart.chart.canvasy(0)))
            with patch.object(chart, "showTooltip") as tooltip:
                chart.showBarDetails(event)
            return tooltip.call_args.args[0]

        for mode in ("columns", "stacked"):
            chart.mode.set(mode)
            chart.drawChart()
            outlines = {chart.barDetails[item][3]: chart.chart.coords(item)
                        for item in chart.chart.find_withtag("budget-outline")}
            foodBar = next(chart.chart.coords(item) for item in chart.chart.find_withtag("category-bar")
                           if chart.barDetails[item][3] == "Food")
            food, idle = outlines["Food"], outlines["Idle"]
            foodTop = idle[1] if mode == "stacked" else foodBar[1]
            self.assertIn("Budget: 40,00 €\nSpent: 10,00 €\nRemaining: 30,00 €\nUsed: 25.0%",
                          hover((food[0] + food[2]) / 2, (food[1] + foodTop) / 2))
            self.assertIn("Budget: 20,00 €\nSpent: 0,00 €\nRemaining: 20,00 €\nUsed: 0.0%",
                          hover((idle[0] + idle[2]) / 2, (idle[1] + idle[3]) / 2))
            self.assertTrue(hover((foodBar[0] + foodBar[2]) / 2, (foodBar[1] + foodBar[3]) / 2).startswith("Food\n"))

        chart.mode.set("columns")
        chart.groupSmall.set(True)
        chart.smallPercentage = 50
        chart.updateChart()
        group = next(chart.chart.coords(item) for item in chart.chart.find_withtag("budget-outline")
                     if chart.barDetails[item][3] == chart.smallGroupName)
        self.assertIn("Budget: 20,00 €\nSpent: 0,00 €\nRemaining: 20,00 €\nUsed: 0.0%",
                      hover((group[0] + group[2]) / 2, (group[1] + group[3]) / 2))

    def testUnstackingHidesBudgetUntilManuallyEnabled(self):
        saveMovement(self.connection, "2024-01-10", "Gasto", "Food expense", "20")
        with self.connection:
            self.connection.execute("INSERT INTO concepts (name) VALUES ('Idle')")
            self.connection.execute(
                "UPDATE concept_categories SET category = 'COMIDA' WHERE description = 'Food expense'")
            period = self.connection.execute("SELECT id FROM category_budget_periods").fetchone()[0]
            self.connection.executemany(
                "INSERT INTO category_budgets (category, budgetPeriodId, cents) VALUES (?, ?, ?)",
                [("COMIDA", period, 2500), ("Idle", period, 500)])
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        chart = app.expenseCategoryChart
        chart.groupSmall.set(False)
        app.monthlyTabs.select(chart)
        self.root.deiconify()
        self.root.update()
        chart.showBudgetOption.invoke()
        self.assertIn("Idle", chart.displayCategories)
        with patch.object(app.viewSettings, "save", return_value=False):
            chart.stackedOption.invoke()
        self.assertEqual(chart.mode.get(), "stacked")
        self.assertTrue(chart.showBudget.get())
        chart.stackedOption.invoke()
        self.assertEqual(chart.mode.get(), "columns")
        self.assertFalse(chart.showBudget.get())
        self.assertFalse(chart.chart.find_withtag("budget-outline"))
        self.assertNotIn("Idle", chart.displayCategories)
        chart.showBudgetOption.invoke()
        self.assertTrue(chart.showBudget.get())
        self.assertIn("Idle", chart.displayCategories)
        self.assertTrue(chart.chart.find_withtag("budget-outline"))
        app.refresh()
        self.assertTrue(chart.showBudget.get())
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "view.sqlite3"
            copy = sqlite3.connect(path)
            self.connection.backup(copy)
            copy.close()
            connection = openDatabase(path)
            window = tk.Toplevel(self.root)
            reopened = Application(window, connection)
            self.assertEqual(reopened.expenseCategoryChart.mode.get(), "columns")
            self.assertTrue(reopened.expenseCategoryChart.showBudget.get())
            reopened.expenseCategoryChart.stackedOption.invoke()
            self.assertEqual(reopened.expenseCategoryChart.mode.get(), "stacked")
            self.assertFalse(reopened.expenseCategoryChart.showBudget.get())
            window.destroy()
            connection.close()
        with patch.object(app.viewSettings, "save", return_value=False):
            chart.stackedOption.invoke()
        self.assertEqual(chart.mode.get(), "columns")
        self.assertTrue(chart.showBudget.get())
        chart.stackedOption.invoke()
        self.assertEqual(chart.mode.get(), "stacked")
        self.assertFalse(chart.showBudget.get())
        self.assertFalse(chart.chart.find_withtag("budget-outline"))
        chart.showBudgetOption.invoke()
        self.assertTrue(chart.showBudget.get())
        self.assertTrue(chart.chart.find_withtag("budget-outline"))
        chart.stackedOption.invoke()
        self.assertFalse(chart.showBudget.get())
        self.assertEqual(self.connection.execute(
            "SELECT value FROM app_settings WHERE key = 'view_expenseShowBudget'").fetchone(), ("false",))

    def testBudgetGroupingUsesEachMonthIncludingUnspentCategories(self):
        saveMovement(self.connection, "2024-01-10", "Gasto", "Main expense", "100")
        saveMovement(self.connection, "2024-01-11", "Gasto", "Unbudgeted expense", "1")
        saveMovement(self.connection, "2024-02-10", "Ingreso", "Income", "100")
        with self.connection:
            self.connection.executemany("INSERT INTO concepts (name) VALUES (?)",
                                        [("Main",), ("Idle1",), ("Idle2",), ("Unbudgeted",)])
            self.connection.execute(
                "UPDATE concept_categories SET category = 'Main' WHERE description = 'Main expense'")
            self.connection.execute(
                "UPDATE concept_categories SET category = 'Unbudgeted' WHERE description = 'Unbudgeted expense'")
            period = self.connection.execute("SELECT id FROM category_budget_periods").fetchone()[0]
            self.connection.executemany(
                "INSERT INTO category_budgets (category, budgetPeriodId, cents) VALUES (?, ?, ?)",
                [("Main", period, 10000), ("Idle1", period, 100), ("Idle2", period, 200)])
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        chart = app.expenseCategoryChart
        app.monthlyTabs.select(chart)
        self.root.deiconify()
        self.root.update()
        chart.mode.set("columns")
        chart.showBudgetOption.invoke()
        self.root.update()
        self.assertEqual(chart.smallCategoryMembers["2024-01"], {"Idle1", "Idle2", "Unbudgeted"})
        self.assertEqual(chart.smallCategoryMembers["2024-02"], {"Idle1", "Idle2"})
        self.assertEqual(chart.categoryBudget("2024-01", chart.smallGroupName), 300)
        self.assertEqual(chart.categoryBudget("2024-02", chart.smallGroupName), 300)
        self.assertIn("Budget: Not set\nRemaining: N/A\nUsed: N/A",
                      chart.monthTooltipText("2024-01"))
        outlines = [(chart.barDetails[item][2], chart.barDetails[item][3])
                    for item in chart.chart.find_withtag("budget-outline")]
        self.assertCountEqual(outlines, [
            ("2024-01", "Main"), ("2024-01", chart.smallGroupName),
            ("2024-02", "Main"), ("2024-02", chart.smallGroupName)])
        groupOutline = next(item for item in chart.chart.find_withtag("budget-outline")
                            if chart.barDetails[item][2:] == ("2024-01", chart.smallGroupName))
        with patch.object(chart, "barAt", return_value=groupOutline), patch.object(chart, "showTooltip") as tooltip:
            chart.showBarDetails(Mock())
        self.assertIn("Budget: 3,00 € (partial)", tooltip.call_args.args[0])
        chart.budgetLimits[("2024-02", "Idle1")] = 4000
        chart.updateChart()
        self.assertEqual(chart.barMembers("2024-01", chart.smallGroupName), {"Idle1", "Idle2", "Unbudgeted"})
        self.assertEqual(chart.barMembers("2024-02", chart.smallGroupName), {"Idle2"})
        self.assertEqual(chart.categoryBudget("2024-01", chart.smallGroupName), 300)
        self.assertEqual(chart.categoryBudget("2024-02", chart.smallGroupName), 200)
        chart.groupSmallOption.invoke()
        self.assertEqual(len(chart.chart.find_withtag("budget-outline")), 6)
        chart.mode.set("stacked")
        chart.drawChart()
        self.assertEqual(len(chart.chart.find_withtag("budget-outline")), 6)

    def testBudgetAxisTracksVisibleMonths(self):
        chart = ExpenseCategoryChart(self.root)
        chart.pack(fill="both", expand=True)
        self.root.geometry("550x300")
        self.root.deiconify()
        months = [f"{2023 + index // 12}-{index % 12 + 1:02d}" for index in range(24)]
        chart.budgetLimits = {(month, "Food"): 1200 for month in months}
        chart.budgetLimits[(months[0], "Food")] = 100000
        chart.setRows([(month, {"Food": 1000, "Rent": 200}) for month in months], ["Food", "Rent"])
        self.root.update()
        chart.showBudgetOption.invoke()
        self.root.update()
        self.assertEqual(parseBankAmount(chart.axisMaximumText.get()), 1200)
        visibleEnd = min(len(chart.displayRows), math.ceil(
            (chart.chart.canvasx(0) + chart.chart.winfo_width()) / chart.chartGroupWidth))
        self.assertEqual(chart.axisRange[1], visibleEnd)
        chart.budgetLimits[(chart.displayRows[visibleEnd][0], "Food")] = 50000
        chart.drawChart()
        self.root.update()
        self.assertEqual(parseBankAmount(chart.axisMaximumText.get()), 1200)
        chart.budgetLimits[(chart.displayRows[visibleEnd - 1][0], "Food")] = 3000
        chart.drawChart()
        self.root.update()
        self.assertEqual(parseBankAmount(chart.axisMaximumText.get()), 3000)
        chart.chart.xview_moveto(1)
        self.root.update()
        self.assertEqual(parseBankAmount(chart.axisMaximumText.get()), 100000)
        self.assertGreater(chart.chart.xview()[0], 0)
        chart.chart.xview_moveto(0)
        self.root.update()
        self.assertEqual(parseBankAmount(chart.axisMaximumText.get()), 3000)
        chart.mode.set("columns")
        chart.drawChart()
        chart.chart.xview_moveto(0.5)
        self.root.update()
        first = max(0, math.floor(chart.chart.canvasx(0) / chart.chartGroupWidth))
        end = min(len(chart.displayRows), math.ceil(
            (chart.chart.canvasx(0) + chart.chart.winfo_width()) / chart.chartGroupWidth))
        self.assertEqual(chart.axisRange, (first, end))
        expected = max([1000] + [chart.budgetLimits[(month, "Food")]
                                  for month, _ in chart.displayRows[first:end]])
        self.assertEqual(parseBankAmount(chart.axisMaximumText.get()), expected)
        chart.axisMaximumOverride = 5000
        chart.chart.xview_moveto(1)
        self.root.update()
        chart.drawChart()
        self.assertEqual(chart.axisMaximumOverride, 5000)
        chart.destroy()

    def testCategoryBudgetPeriodsAndValues(self):
        app = Application(self.root, self.connection)
        periods = self.connection.execute(
            "SELECT id, startDate, endDate FROM category_budget_periods").fetchall()
        self.assertEqual([(start, end) for _, start, end in periods], [(None, None)])
        defaultColumn = f"budget{periods[0][0]}"
        self.assertTrue(
            app.availableConcepts.heading(defaultColumn, "text").startswith(
                "Name1 (From beginning - Until the end)"))
        self.assertTrue(app.saveBudgetPeriod("2026-01-01", "2026-12-31"))
        period = self.connection.execute(
            "SELECT id FROM category_budget_periods "
            "WHERE startDate = '2026-01-01' AND endDate = '2026-12-31'").fetchone()[0]
        self.assertTrue(
            app.availableConcepts.heading(
                f"budget{period}", "text").startswith(
                    "Name2 (2026-01-01 - 2026-12-31)"))
        item = next(item for item in app.availableConcepts.get_children()
                    if app.availableConcepts.set(item, "name") == "COMIDA")
        app.budgetEdit = (item, period, self.connection)
        app.budgetValue.set("250,50 €")
        app.budgetEditor.place(x=0, y=0, width=100, height=20)
        self.assertTrue(app.finishCategoryBudget())
        self.assertEqual(
            self.connection.execute(
                "SELECT cents FROM category_budgets "
                "WHERE category = 'COMIDA' AND budgetPeriodId = ?", (period,)
            ).fetchone(), (25050,))
        self.assertEqual(
            app.availableConcepts.set(item, f"budget{period}"), "250,50 €")

    def testCategoryEnterMovesFromNewNameToBudget(self):
        app = Application(self.root, self.connection)
        with patch.object(app.availableConcepts, "bbox", return_value=(0, 0, 180, 22)):
            app.openNewCategory()
            app.newConcept.set("New category")
            app.moveNewCategoryEdit()
            self.assertTrue(app.budgetEditor.winfo_manager())
            self.assertEqual(app.availableConcepts.set(app.budgetEdit[0], "name"), "New category")
            self.assertEqual(app.newConcept.get(), "")
            self.assertIsNotNone(self.connection.execute(
                "SELECT name FROM concepts WHERE name = ?", ("New category",)).fetchone())
            app.cancelCategoryBudget()

    def testCategoryBudgetEnterMovesToNextPeriodThenRow(self):
        app = Application(self.root, self.connection)
        self.assertTrue(app.saveBudgetPeriod("2026-01-01", "2026-12-31"))
        table = app.availableConcepts
        columns = [column for column in table["columns"] if column.startswith("budget")]
        rows = [item for item in table.get_children() if item != "__new"]
        with patch.object(table, "bbox", return_value=(0, 0, 180, 22)):
            app.openCategoryBudget(rows[0], columns[0])
            app.budgetValue.set("10")
            app.moveCategoryBudgetEdit()
            self.assertEqual(app.budgetEdit[:2], (rows[0], int(columns[1][6:])))
            app.moveCategoryBudgetEdit()
            self.assertEqual(app.renameCategoryItem, rows[1])
            self.assertTrue(app.renameCategoryEntry.winfo_manager())
            app.cancelRenameCategory()

    def testCategoryNameNavigationOpensBudgetAfterRename(self):
        app = Application(self.root, self.connection)
        table = app.availableConcepts
        item = next(row for row in table.get_children()
                    if table.set(row, "name") == "COMIDA")
        with patch.object(table, "bbox", return_value=(0, 0, 180, 22)):
            app.openCategoryName(item)
            app.renameCategoryValue.set("FOOD")
            app.moveRenameCategoryEdit()
            self.assertEqual(table.set(app.budgetEdit[0], "name"), "FOOD")
            self.assertTrue(app.budgetEditor.winfo_manager())
            app.cancelCategoryBudget()

    def testCategoryTabMovesFromNameToBudgetAndNextRow(self):
        app = Application(self.root, self.connection)
        self.root.deiconify()
        app.tabs.select(app.conceptsFrame)
        self.root.update()
        table = app.availableConcepts
        rows = [item for item in table.get_children() if item != "__new"]
        with patch.object(table, "bbox", return_value=(0, 0, 180, 22)):
            app.openCategoryName(rows[0])
            app.renameCategoryEntry.focus_force()
            self.root.update()
            app.renameCategoryEntry.event_generate("<Tab>")
            self.root.update()
            self.assertEqual(app.budgetEdit[0], rows[0])
            app.budgetEditor.focus_force()
            self.root.update()
            app.budgetEditor.event_generate("<Tab>")
            self.root.update()
            self.assertEqual(app.renameCategoryItem, rows[1])
            app.cancelRenameCategory()

    def testCategoryMeanUsesSelectedPeriodMonths(self):
        for month, amount in (("01", "10"), ("02", "20"), ("03", "30")):
            saveMovement(
                self.connection, f"2024-{month}-15",
                "Gasto", "Food market", amount)
        self.connection.execute(
            "UPDATE concept_categories SET category = 'COMIDA' "
            "WHERE description = 'Food market'")
        app = Application(self.root, self.connection)
        app.periodStart.set("2024-01-01")
        app.periodEnd.set("2024-03-31")
        app.applyPeriod()
        item = next(
            item for item in app.availableConcepts.get_children()
            if app.availableConcepts.set(item, "name") == "COMIDA")
        self.assertEqual(
            app.availableConcepts.set(item, "mean"), "20,00 €")
        self.assertEqual(
            app.availableConcepts.set(item, "total"), "60,00 €")
        with patch("Expenses.messagebox.showerror"):
            self.assertFalse(app.saveBudgetPeriod("2026-12-31", "2026-01-01"))

    def testCategoryBudgetColumnsAndVisibleMonthCount(self):
        for month in range(1, 5):
            saveMovement(
                self.connection, f"2024-{month:02d}-15",
                "Gasto", "Budget month", str(month * 10))
        self.connection.execute(
            "UPDATE concept_categories SET category = 'COMIDA' "
            "WHERE description = 'Budget month'")
        app = Application(self.root, self.connection)
        app.periodStart.set("2024-01-01")
        app.periodEnd.set("2024-04-30")
        app.applyPeriod()
        self.assertTrue(app.saveBudgetPeriod(
            "2026-01-01", "2026-12-31"))
        latest = self.connection.execute(
            "SELECT id FROM category_budget_periods "
            "ORDER BY startDate DESC LIMIT 1").fetchone()[0]
        displayColumns = tuple(app.availableConcepts["displaycolumns"])
        self.assertEqual(
            displayColumns[:2], ("name", f"budget{latest}"),
            tuple(app.availableConcepts["columns"]))
        spendingColumns = [
            column for column in displayColumns
            if column.startswith("spent")]
        self.assertEqual(len(spendingColumns), 3)
        self.assertEqual(displayColumns[-2:], ("mean", "total"))
        app.categorySpendingMonthCount.set("2")
        self.assertTrue(app.changeCategorySpendingMonthCount())
        self.assertEqual(
            len([
                column
                for column in app.availableConcepts["displaycolumns"]
                if column.startswith("spent")]),
            2)
        self.assertEqual(
            self.connection.execute(
                "SELECT value FROM app_settings "
                "WHERE key = 'view_categorySpendingMonths'").fetchone(),
            ("2",))

    def testConceptCategoriesAreUniqueAndPersist(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "categories.sqlite3"
            connection = openDatabase(path)
            try:
                for day, description in (("2024-01-01", "Coffee"), ("2024-01-01", "Coffee"),
                                         ("2024-01-02", "coffee"), ("2023-01-01", "Old")):
                    saveMovement(connection, day, "Gasto", description, "1")
                app = Application(self.root, connection)
                app.reducedConcepts.set(False)
                app.changeConceptMode()
                app.periodStart.set("2024-01-01")
                app.periodEnd.set("2024-01-31")
                app.applyPeriod()
                self.assertNotIn(str(app.duplicatesFrame), app.tabs.tabs())
                self.assertEqual([app.conceptsTable.set(item, "description") for item in app.conceptsTable.get_children()],
                                 ["Coffee", "coffee", "Old"])
                app.newConcept.set("Food")
                app.addConcept()
                app.tabs.select(app.uniqueFrame)
                self.root.deiconify()
                self.root.update()
                self.assertFalse(app.buttons.winfo_ismapped())
                item = app.conceptItems["Coffee"]
                app.conceptsTable.see(item)
                self.root.update()
                x, y, width, height = app.conceptsTable.bbox(item, "category")
                app.conceptsTable.event_generate("<Button-1>", x=x + width // 2, y=y + height // 2)
                self.root.update()
                self.assertTrue(app.categoryEntry.winfo_ismapped())
                app.categoryValue.set("Food")
                app.categoryEntry.event_generate("<<ComboboxSelected>>")
                self.root.update()
                self.assertEqual(connection.execute("SELECT category FROM concept_categories WHERE description = 'Coffee'").fetchone(), ("Food",))
                self.assertEqual([app.table.set(item, "category") for item in app.table.get_children()], ["", "Food", "Food"])
                self.assertEqual(app.duplicatesTable.set("local:2", "category"), "Food")
                saveMovement(connection, "2024-01-03", "Gasto", "Coffee", "2")
                app.refresh()
                self.assertEqual(app.table.set("5", "category"), "Food")
                reopened = openExistingDatabase(path)
                try:
                    self.assertEqual(dict(reopened.execute("SELECT description, category FROM concept_categories")),
                                     {"Coffee": "Food", "coffee": "", "Old": ""})
                finally:
                    reopened.close()

                x, y, width, height = app.conceptsTable.bbox(app.conceptItems["Coffee"], "category")
                app.conceptsTable.event_generate("<Button-1>", x=x + width // 2, y=y + height // 2)
                self.root.update()
                app.categoryValue.set("")
                app.categoryEntry.event_generate("<<ComboboxSelected>>")
                self.root.update()
                self.assertEqual(connection.execute("SELECT category FROM concept_categories WHERE description = 'Coffee'").fetchone(), ("",))
                self.assertEqual(app.duplicatesTable.set("local:2", "category"), "")
                app.tabs.select(0)
                self.root.update()
                self.assertTrue(app.buttons.winfo_ismapped())
            finally:
                connection.close()

    def testBudgetPeriodAcceptsSmartDayAndNever(self):
        with patch(
                "manageCategoryActions.date",
                wraps=date) as currentDate:
            currentDate.today.return_value = date(2026, 11, 15)
            self.assertEqual(
                parseBudgetDate("1"), "2026-12-01")
            self.assertEqual(
                parseBudgetDate(
                    "1", date(2026, 11, 20), isEnd=True),
                "2026-12-01")
            self.assertIsNone(parseBudgetDate("Never"))

    def testBudgetColumnsFollowDateDirection(self):
        with self.connection:
            self.connection.executemany(
                "INSERT INTO category_budget_periods "
                "(startDate, endDate, name) VALUES (?, ?, ?)",
                (("2025-01-01", "2025-12-31", "Past"),
                 ("2026-01-01", "2026-12-31", "Current")))
        app = Application(self.root, self.connection)
        self.assertEqual(
            [period[1] for period in app.budgetPeriods],
            ["2026-01-01", "2025-01-01", None])
        app.dateDescending.set(False)
        app.changeDateOrder()
        self.assertEqual(
            [period[1] for period in app.budgetPeriods],
            [None, "2025-01-01", "2026-01-01"])

    def testConceptListAndConservativeManualAssignment(self):
        for day, description in (("2024-01-01", "CAFÉ CENTRAL"), ("2024-01-02", "Mercado de barrio"),
                                 ("2024-01-03", "Super Mercado norte"), ("2024-01-04", "Hipermercado"),
                                 ("2023-01-01", "Cafe Metro")):
            saveMovement(self.connection, day, "Gasto", description, "1")
        app = Application(self.root, self.connection)
        app.tabs.select(app.categoriesFrame)
        self.root.deiconify()
        self.root.update()
        self.assertEqual(app.tabs.tab(app.uniqueFrame, "text"), "Concepts")
        self.assertEqual(app.tabs.tab(app.categoriesFrame, "text"), "Budgets")
        self.assertEqual(app.tabs.index(app.categoriesFrame), app.tabs.index(app.monthlyFrame) + 1)
        self.assertEqual(app.tabs.index(app.uniqueFrame), app.tabs.index(app.categoriesFrame) + 1)
        for name in ("Café", "Mercado", "Super Mercado"):
            app.newConcept.set(name)
            app.addConcept()
        self.assertEqual(
            [app.availableConcepts.set(item, "name")
             for item in app.availableConcepts.get_children()
             if app.availableConcepts.set(item, "name") not in DEFAULT_CATEGORIES
             or app.availableConcepts.set(item, "name") == ""],
            ["Café", "Mercado", "Super Mercado", ""])
        app.newConcept.set("cafe")
        with patch("Expenses.messagebox.showerror") as error:
            app.addConcept()
        error.assert_called_once()
        app.tabs.select(app.uniqueFrame)
        self.root.update()
        app.conceptsTable.selection_set(app.conceptItems["Cafe Metro"])
        self.root.update()
        app.categoryValue.set("Manual")
        app.saveCategory()
        self.assertEqual(dict(self.connection.execute("SELECT description, category FROM concept_categories")), {
            "CAFÉ CENTRAL": "", "Mercado de barrio": "", "Super Mercado norte": "",
            "Hipermercado": "", "Cafe Metro": "Manual",
        })
        self.assertIn("Manual", [app.availableConcepts.set(item, "name") for item in app.availableConcepts.get_children()])

    def testCheckCategoryMovementsShowsAllAssignedRows(self):
        for day, kind, description in (
                ("2023-01-01", "Gasto", "Old"),
                ("2024-01-01", "Ingreso", "Income"),
                ("2024-01-02", "Gasto", "Other")):
            saveMovement(self.connection, day, kind, description, "10")
        with self.connection:
            self.connection.executemany(
                "INSERT INTO concepts (name) VALUES (?)", [("Food",), ("Merged",)])
            self.connection.executemany(
                "UPDATE concept_categories SET category = ? WHERE description = ?",
                [("Food", "Old"), ("Food", "Income"), ("Merged", "Other")])
            self.connection.execute(
                "INSERT INTO category_merges (member, target) VALUES ('Merged', 'Food')")
        app = Application(self.root, self.connection)
        app.periodStart.set("2024-01-01")
        app.periodEnd.set("2024-12-31")
        app.applyPeriod()
        app.selectedMonths.add("2024-01")
        app.disabledExpenseCategories.add("Food")
        app.tableFilter.text.set("no matches")
        app.tableFilter.columnFilters["type"] = ({"Expense"}, None, None)
        table = app.availableConcepts
        item = next(item for item in table.get_children() if table.set(item, "name") == "Food")
        with patch.object(table, "identify_row", return_value=item), patch.object(
                app.categoryMenu, "tk_popup"):
            app.showCategoryMenu(SimpleNamespace(y=1, x_root=1, y_root=1))
        app.categoryMenu.invoke("Check movements")
        self.assertEqual(app.tabs.select(), str(app.listFrame))
        self.assertEqual({app.table.set(row, "description") for row in app.table.get_children()},
                         {"Old", "Income"})
        self.assertEqual(app.tableFilter.text.get(), "")
        self.assertEqual(app.tableFilter.columnFilters, {})
        self.assertIn("All dates", app.movementScopeMessage.get())
        app.refresh()
        self.assertEqual({app.table.set(row, "description") for row in app.table.get_children()},
                         {"Old", "Income"})
        app.showAllMovements()
        self.assertFalse(app.movementScopeAllDates)

    def testCategoryOrderMatchesChart(self):
        for day, description, amount in (
                ("2024-01-01", "First", "20"),
                ("2024-01-02", "Second", "10"),
                ("2024-02-01", "First", "5"),
                ("2024-02-02", "Second", "90")):
            saveMovement(self.connection, day, "Gasto", description, amount)
        with self.connection:
            self.connection.executemany(
                "INSERT INTO concepts (name) VALUES (?)", [("Test Alpha",), ("Test Beta",)])
            self.connection.executemany(
                "UPDATE concept_categories SET category = ? WHERE description = ?",
                [("Test Alpha", "First"), ("Test Beta", "Second")])
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        chart = app.expenseCategoryChart
        chart.groupSmall.set(False)
        chart.updateChart()
        app.tabs.select(app.categoriesFrame)
        app.availableConceptsFilter.text.set("Test ")
        self.root.deiconify()
        self.root.update()
        table = app.availableConcepts
        names = lambda: [table.set(item, "name") for item in table.get_children() if item != "__new"]
        bars = lambda month: [chart.barDetails[item][3] for item in chart.chart.find_withtag("category-bar")
                              if chart.barDetails[item][2] == month]
        self.assertEqual(names(), ["Test Beta", "Test Alpha"])
        self.assertEqual(bars("2024-01"), ["Test Beta", "Test Alpha"])
        self.assertEqual(bars("2024-02"), ["Test Beta", "Test Alpha"])
        app.periodStart.set("2024-01-01")
        app.periodEnd.set("2024-01-31")
        self.assertTrue(app.applyPeriod())
        self.assertEqual(names(), ["Test Alpha", "Test Beta"])
        self.assertEqual(bars("2024-01"), ["Test Alpha", "Test Beta"])
        app.setRecentPeriod(0)
        source, target = table.get_children()[:2]
        start, end = table.bbox(target, "name"), table.bbox(source, "name")
        table.event_generate("<Button-1>", x=start[0] + 10, y=start[1] + start[3] // 2)
        table.event_generate("<B1-Motion>", x=end[0] + 10, y=end[1] + end[3] // 2)
        table.event_generate("<ButtonRelease-1>", x=end[0] + 10, y=end[1] + end[3] // 2)
        self.root.update()
        self.assertEqual(app.categoryOrderChoice.get(), "OrderByUser")
        self.assertEqual(chart.categoryOrderChoice.get(), "OrderByUser")
        self.assertEqual(names(), ["Test Alpha", "Test Beta"])
        self.assertEqual(bars("2024-01"), ["Test Alpha", "Test Beta"])
        self.assertEqual(bars("2024-02"), ["Test Alpha", "Test Beta"])
        budgetColumn = next(
            column for column in table["columns"]
            if column.startswith("budget"))
        for item, value in zip(
                table.get_children()[:-1], ("1", "2")):
            table.set(item, budgetColumn, value)
        userOrder = list(app.categoryUserOrder)
        app.availableConceptsFilter.sort(
            budgetColumn, descending=True)
        self.assertEqual(app.categoryUserOrder, userOrder)
        self.assertEqual(
            app.categoryOrderMode, "user")
        self.assertEqual(
            bars("2024-01"), ["Test Alpha", "Test Beta"])
        chart.mode.set("columns")
        chart.fixedCategoryOrder.set(False)
        chart.drawChart()
        self.assertEqual(bars("2024-01"), ["Test Alpha", "Test Beta"])
        self.assertEqual(bars("2024-02"), ["Test Alpha", "Test Beta"])
        self.assertEqual(table.get_children()[-1], "__new")
        app.monthlyTabs.select(chart)
        self.root.update()
        self.assertTrue(chart.categoryOrderChoice.winfo_ismapped())
        self.assertLessEqual(chart.categoryOrderChoice.winfo_rooty() + chart.categoryOrderChoice.winfo_height(),
                             chart.legend.winfo_rooty())
        with patch.object(app.viewSettings, "save", return_value=False):
            chart.categoryOrderChoice.set("OrderByAmount")
            chart.categoryOrderChoice.event_generate("<<ComboboxSelected>>")
        self.assertEqual(chart.categoryOrderChoice.get(), "OrderByUser")
        self.assertEqual(app.categoryOrderChoice.get(), "OrderByUser")
        chart.categoryOrderChoice.set("OrderByAmount")
        chart.categoryOrderChoice.event_generate("<<ComboboxSelected>>")
        self.assertEqual(app.categoryOrderChoice.get(), "OrderByAmount")
        self.assertEqual(names(), ["Test Beta", "Test Alpha"])
        self.assertEqual(bars("2024-01"), ["Test Beta", "Test Alpha"])
        app.categoryOrderChoice.set("OrderByUser")
        app.changeCategoryOrder()
        self.assertEqual(chart.categoryOrderChoice.get(), "OrderByUser")
        self.assertEqual(names(), ["Test Alpha", "Test Beta"])
        self.assertTrue(app.renameCategory("Test Alpha", "Test Renamed"))
        self.assertEqual(names(), ["Test Renamed", "Test Beta"])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "categories.sqlite3"
            copy = sqlite3.connect(path)
            self.connection.backup(copy)
            copy.close()
            reopenedConnection = openDatabase(path)
            window = tk.Toplevel(self.root)
            reopened = Application(window, reopenedConnection)
            self.assertEqual(reopened.categoryOrderChoice.get(), "OrderByUser")
            self.assertEqual(reopened.expenseCategoryChart.categoryOrderChoice.get(), "OrderByUser")
            self.assertLess(reopened.categoryUserOrder.index("Test Renamed"),
                            reopened.categoryUserOrder.index("Test Beta"))
            window.destroy()
            reopenedConnection.close()

    def testMonthlyExpenseCategoriesAndEditing(self):
        for day, kind, description, amount in (
            ("2024-01-01", "Gasto", "Coffee", "10"),
            ("2024-01-02", "Gasto", "Rent", "3"),
            ("2024-01-03", "Gasto", "Unknown", "2"),
            ("2024-01-04", "Ingreso", "Income", "100"),
            ("2024-02-01", "Gasto", "Coffee", "5"),
            ("2023-12-31", "Gasto", "Coffee", "999"),
            ("2024-03-01", "Ahorro", "Savings", "50"),
        ):
            saveMovement(self.connection, day, kind, description, amount)
        with self.connection:
            self.connection.executemany("INSERT INTO concepts (name) VALUES (?)", [("Food",), ("Housing",)])
            self.connection.executemany("UPDATE concept_categories SET category = ? WHERE description = ?",
                                        [("Food", "Coffee"), ("Housing", "Rent")])
        with self.connection:
            self.connection.execute(
                "INSERT INTO app_settings (key, value) VALUES ('view_dateDescending', 'false')")
        app = Application(self.root, self.connection)
        self.assertEqual(
            app.tabs.index(app.productsFrame), len(app.tabs.tabs()) - 1)
        app.periodStart.set("2024-01-01")
        app.periodEnd.set("2024-02-28")
        app.applyPeriod()
        self.assertTrue(app.monthlyTable.showCategories.get())
        table = app.monthlyTable.table
        self.assertEqual([table.heading(column, "text").split(" ▾")[0] for column in table["columns"]],
                         ["Month", "Profit", "Income", "Expenses", "Food", "Housing", "Uncategorized"])
        self.assertEqual([table.item(item, "values") for item in table.get_children()], [
            ("2024-01", "85,00 €", "100,00 €", "15,00 €", "10,00 €", "3,00 €", "2,00 €"),
            ("2024-02", "-5,00 €", "0,00 €", "5,00 €", "5,00 €", "0,00 €", "0,00 €"),
        ])
        app.monthlyTable.categoriesOption.invoke()
        self.assertEqual([table.heading(column, "text").split(" ▾")[0] for column in table["columns"]],
                         ["Month", "Profit", "Income", "Expenses"])
        app.monthlyTable.categoriesOption.invoke()
        self.assertEqual(app.expenseCategoryChart.categories, ["Food", "Housing", None])
        self.assertTrue(
            app.availableConcepts.heading(
                "spent202401", "text").startswith(
                    "January · 15,00 €"))
        with patch("Expenses.colorchooser.askcolor", return_value=((1, 2, 3), "#2468ac")):
            app.editGeneralChartColor("income")
        self.assertEqual(self.connection.execute(
            "SELECT value FROM app_settings WHERE key = 'general_color_income'").fetchone(), ("#2468ac",))
        self.assertEqual(app.monthlyChart.legendColors["income"], "#2468ac")
        with patch("Expenses.colorchooser.askcolor", return_value=((1, 2, 3), "#abcdef")):
            app.editLegendCategoryColor("Food")
        self.assertEqual(self.connection.execute("SELECT color FROM concepts WHERE name = 'Food'").fetchone(), ("#abcdef",))
        self.assertEqual(len(app.expenseCategoryChart.chart.find_withtag("category-bar")), 4)
        self.assertEqual([app.expenseCategoryChart.chart.itemcget(item, "text")
                          for item in app.expenseCategoryChart.chart.find_withtag("category-value")],
                         ["10", "3", "2", "5"])
        self.assertTrue(all(float(app.expenseCategoryChart.chart.itemcget(item, "angle")) == 0
                            for item in app.expenseCategoryChart.chart.find_withtag("category-value")))
        chartView = app.expenseCategoryChart
        self.assertEqual(chartView.mode.get(), "stacked")
        bars = [chartView.chart.coords(item) for item in chartView.chart.find_withtag("category-bar")]
        self.assertAlmostEqual(bars[0][1], bars[1][3])
        self.assertAlmostEqual(bars[1][1], bars[2][3])
        self.assertAlmostEqual((bars[0][3] - bars[0][1]) / (bars[1][3] - bars[1][1]), 10 / 3)
        self.assertEqual([chartView.chart.itemcget(item, "text") for item in chartView.chart.find_withtag("category-value")],
                         ["10", "3", "2", "5"])
        for item in chartView.chart.find_withtag("category-bar"):
            category = chartView.barDetails[item][3]
            expected = chartView.categoryColors.get(category)
            if expected: self.assertEqual(chartView.chart.itemcget(item, "fill"), expected)
        chartView.stackedOption.invoke()
        self.assertEqual(chartView.mode.get(), "columns")
        app.tabs.select(app.uniqueFrame)
        self.root.deiconify()
        self.root.update()
        app.conceptsTable.selection_set(app.conceptItems["Unknown"])
        self.root.update()
        app.categoryValue.set("Food")
        app.saveCategory()
        self.assertEqual(table.item(table.get_children()[0], "values"), ("2024-01", "85,00 €", "100,00 €", "15,00 €", "12,00 €", "3,00 €"))
        app.tabs.select(app.monthlyFrame)
        self.root.update()
        self.assertTrue(any(line.winfo_ismapped() for line in table._columnLines.lines))
        app.tabs.select(app.categoriesFrame)
        self.root.update()
        app.availableConcepts.see("__new")
        x, y, width, height = app.availableConcepts.bbox("__new", "name")
        app.availableConcepts.event_generate("<Button-1>", x=x + width // 2, y=y + height // 2)
        self.root.update()
        self.assertTrue(app.newCategoryEntry.winfo_ismapped())
        app.newCategoryEntry.focus_force()
        self.root.update()
        app.newConcept.set("Transport")
        app.availableConcepts.focus_force()
        self.root.update()
        self.assertEqual(self.connection.execute("SELECT name FROM concepts WHERE name = 'Transport'").fetchone(), ("Transport",))
        self.assertTrue(
            tuple(app.availableConcepts["columns"])[:2] == ("name", "merged"))
        housing = next(item for item in app.availableConcepts.get_children() if app.availableConcepts.set(item, "name") == "Housing")
        self.assertEqual(app.availableConcepts.set(housing, "merged"), "Housing")
        self.assertTrue(app.saveCategoryColor("Housing", "#123456"))
        self.assertEqual(self.connection.execute("SELECT color FROM concepts WHERE name = 'Housing'").fetchone(), ("#123456",))
        self.assertEqual(app.categoryColors["Housing"], "#123456")
        self.assertTrue(app.setCategoryMerge("Housing", "Food"))
        self.assertEqual(app.categoryMerges["Housing"], "Food")
        self.assertNotIn("Housing", app.expenseCategoryChart.categories)
        self.assertTrue(app.clearCategoryMerge("Housing"))
        self.assertIn("Housing", app.expenseCategoryChart.categories)
        housing = next(item for item in app.availableConcepts.get_children()
                       if app.availableConcepts.set(item, "name") == "Housing")
        app.availableConcepts.selection_set(housing)
        with patch("Expenses.messagebox.askyesno", return_value=True):
            app.deleteCategory()
        self.assertIsNone(self.connection.execute("SELECT name FROM concepts WHERE name = 'Housing'").fetchone())
        self.assertEqual(self.connection.execute("SELECT category FROM concept_categories WHERE description = 'Rent'").fetchone(), ("",))
        self.assertEqual(table.item(table.get_children()[0], "values"), ("2024-01", "85,00 €", "100,00 €", "15,00 €", "12,00 €", "3,00 €"))
        self.assertEqual([table.heading(column, "text").split(" ▾")[0] for column in table["columns"]],
                         ["Month", "Profit", "Income", "Expenses", "Food", "Uncategorized"])
        with patch("Expenses.simpledialog.askstring", return_value="Nutrition"):
            app.editLegendCategoryName("Food")
        self.assertEqual(self.connection.execute(
            "SELECT category FROM concept_categories WHERE description = 'Coffee'").fetchone(), ("Nutrition",))

    def testApplyAllColorsToSelectedViewGroups(self):
        with self.connection:
            self.connection.execute(
                "INSERT INTO concepts (name) VALUES (?)", ("Test",))
        app = Application(self.root, self.connection)
        categoryColors = dict(app.categoryColors)
        self.assertTrue(app.applyAllColors(
            "#123456", True, True))
        self.assertEqual(self.connection.execute(
            "SELECT color FROM concepts WHERE name = 'Test'").fetchone(),
            (categoryColors["Test"],))
        self.assertEqual(app.monthlyChart.legendColors, {
            "income": "#399a64",
            "expenses": "#d45d5d",
            "profit": "#4875c1"})
        self.assertEqual(self.connection.execute(
            "SELECT value FROM app_settings "
            "WHERE key = 'table_tab_color_movements'").fetchone(),
            ("#123456",))
        app.changeColorMode("none")
        self.assertEqual(self.connection.execute(
            "SELECT value FROM app_settings "
            "WHERE key = 'table_tab_color_movements'").fetchone(),
            ("#123456",))
        self.assertEqual(app.categoryColors, categoryColors)
        self.assertEqual(app.monthlyChart.legendColors, {
            "income": "#399a64",
            "expenses": "#d45d5d",
            "profit": "#4875c1"})
        self.assertTrue(
            app.tableFilter.table._noCategoryColors)
        self.assertTrue(
            app.tableFilter.table._noColorBackground)
        app.changeColorMode("user")
        self.assertEqual(app.categoryColors, categoryColors)
        self.assertFalse(
            app.tableFilter.table._noCategoryColors)
        self.assertFalse(
            app.tableFilter.table._noColorBackground)
        self.assertTrue(app.applyAllColors(
            "#FFFFFF", True, True))
        self.assertEqual(app.categoryColors, categoryColors)
        self.assertTrue(app.applyDefaultColors(True, True))
        self.assertEqual(app.categoryColors, categoryColors)
        self.assertEqual(app.monthlyChart.legendColors, {
            "income": "#399a64",
            "expenses": "#d45d5d",
            "profit": "#4875c1"})
        self.assertEqual(self.connection.execute(
            "SELECT value FROM app_settings "
            "WHERE key = 'table_tab_color_movements'").fetchone(),
            ("default-none",))
        self.assertTrue(app.applyNoColors(True, True))
        self.assertEqual(app.categoryColors, categoryColors)
        self.assertEqual(self.connection.execute(
            "SELECT value FROM app_settings "
            "WHERE key = 'table_tab_color_budgets'").fetchone(),
            ("none",))
        self.assertIsNone(app.noColorTabMarkerColor("movements"))
        self.assertEqual(
            app.noColorTabMarkerColor("projects"),
            app.noColorTabMarkerColor("project_1"))
        self.assertEqual(
            app.noColorTabMarkerColor("tickets"),
            app.noColorTabMarkerColor("products"))
        self.assertEqual(
            app.noColorTabMarkerColor("tickets"),
            app.noColorTabMarkerColor("suppliers"))

    def testStackedCategoryLabelsAndFixedAxis(self):
        app = Application(self.root, self.connection)
        self.root.geometry("720x440")
        self.root.deiconify()
        app.monthlyTabs.select(app.expenseCategoryChart)
        self.root.update()
        view = app.expenseCategoryChart
        self.assertEqual(view.mode.get(), "stacked")
        self.assertTrue(view.groupSmall.get())
        self.assertEqual(view.smallPercentageText.get(), "3")
        view.groupSmallOption.invoke()
        view.stackedOption.invoke()
        categories = [f"Category {index}" for index in range(12)]
        rows = [(f"{2024 + index // 12}-{index % 12 + 1:02d}", {category: 100 for category in categories})
                for index in range(18)]
        view.setRows(rows, categories)
        self.root.update()
        columnsWidth = float(view.chart.cget("scrollregion").split()[2])
        view.stackedOption.invoke()
        self.root.update()
        chart = view.chart
        self.assertLess(float(chart.cget("scrollregion").split()[2]), columnsWidth)
        self.assertEqual(len(chart.find_withtag("category-bar")), len(rows) * len(categories))
        self.assertEqual(float(chart.cget("scrollregion").split()[3]), chart.winfo_height())
        self.assertTrue(view.axis.winfo_ismapped())
        axisLabels = view.axis.find_withtag("axis-label")
        self.assertTrue(axisLabels)
        axisCoordinates = [view.axis.coords(item) for item in axisLabels]
        chart.xview_moveto(0)
        self.root.update()
        self.assertEqual([view.axis.coords(item) for item in axisLabels], axisCoordinates)
        chart.xview_moveto(1)
        self.root.update()
        self.assertGreater(chart.xview()[0], 0)
        self.assertEqual([view.axis.coords(item) for item in axisLabels], axisCoordinates)
        chart.yview_moveto(1)
        self.root.update()
        self.assertEqual(chart.yview()[0], 0)
        self.assertFalse(chart.cget("yscrollcommand"))
        view.setRows([("2024-01", {categories[0]: 1000})], categories[:2])
        self.root.update()
        inside = chart.find_withtag("value-inside")
        self.assertEqual(len(inside), 1)
        self.assertEqual(chart.find_withtag("value-beside"), ())
        self.assertEqual(chart.itemcget(inside[0], "fill"), "white")
        bar = chart.coords(chart.find_withtag("category-bar")[0])
        x, y = chart.coords(inside[0])
        self.assertTrue(bar[0] < x < bar[2] and bar[1] < y < bar[3])

    def testCategoryChartsKeepLegendsHorizontallyAccessible(self):
        categories = [f"Long category name {index} " * 4 for index in range(25)]
        colors = {category: "#123456" for category in categories}
        view = ExpenseCategoryChart(self.root)
        view.groupSmall.set(False)
        view.pack(fill="both", expand=True)
        self.root.geometry("800x220")
        self.root.deiconify()
        self.root.update()
        view.setRows([("2024-01", {category: 100 for category in categories})],
                     categories, categoryColors=colors)
        legend = view.legend
        self.root.update()
        self.assertFalse(view.chart.cget("yscrollcommand"))
        self.assertFalse(legend.cget("yscrollcommand"))
        self.assertEqual(float(view.chart.cget("scrollregion").split()[3]),
                         view.chart.winfo_height())
        region = tuple(map(float, legend.cget("scrollregion").split()))
        self.assertEqual(region[3], legend.winfo_height())
        self.assertGreater(region[2], legend.winfo_width())
        self.assertEqual(len(legend.find_withtag("legend-checkbox")), len(categories) * 2)
        for index in range(len(categories)):
            self.assertLessEqual(legend.bbox(f"legend-category:{index}")[2], region[2])
        legend.xview_moveto(1)
        self.root.update()
        index = len(categories) - 1
        checkbox = next(item for item in legend.find_withtag(f"legend-category:{index}")
                        if legend.type(item) == "rectangle" and "legend-checkbox" in legend.gettags(item))
        x1, y1, x2, y2 = legend.coords(checkbox)
        event = SimpleNamespace(x=(x1 + x2) / 2 - legend.canvasx(0),
                                y=(y1 + y2) / 2 - legend.canvasy(0), state=0)
        view.activateLegendCategory(event)
        self.assertIn(view.renderedLegendCategories[index], view.disabledCategories)
        view.destroy()

    def testGeneralLegendShowsSummaryKindsBesideChart(self):
        saveMovement(self.connection, "2024-01-01", "Ingreso", "Salary", "10")
        saveMovement(self.connection, "2024-01-02", "Gasto", "Coffee", "3")
        with self.connection:
            self.connection.execute("INSERT INTO concepts (name) VALUES ('Food')")
            self.connection.execute(
                "UPDATE concept_categories SET category = 'Food' WHERE description = 'Coffee'")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        self.root.geometry("1000x700")
        self.root.deiconify()
        self.root.update()
        chart = app.monthlyChart
        legend = chart.legend

        def clickLegend(index, tag, time, double=False):
            item = next(item for item in legend.find_withtag(f"legend-category:{index}")
                        if tag in legend.gettags(item) and
                        (tag != "legend-checkbox" or legend.type(item) == "rectangle"))
            x1, y1, x2, y2 = legend.bbox(item)
            for offset in ((0, 100) if double else (0,)):
                legend.event_generate("<ButtonPress-1>", x=(x1 + x2) // 2, y=(y1 + y2) // 2, time=time + offset)
                legend.event_generate("<ButtonRelease-1>", x=(x1 + x2) // 2, y=(y1 + y2) // 2, time=time + offset + 10)
            self.root.update()

        self.assertTrue(legend.winfo_ismapped())
        self.assertGreater(legend.winfo_rootx(), chart.chart.winfo_rootx() + chart.chart.winfo_width())
        self.assertEqual([legend.itemcget(item, "text") for item in legend.find_withtag("legend-name")],
                         ["Income", "Expenses", "Profit"])
        self.assertFalse(app.expenseCategoryChart.legend.winfo_ismapped())
        clickLegend(0, "legend-checkbox", 1000)
        self.assertIn("income", app.disabledSummaryKinds)
        self.assertFalse(chart.chart.find_withtag("income"))
        self.assertNotIn("income", app.monthlyTable.table["columns"])
        legend.focus_force()
        self.root.update()
        self.assertTrue(legend.find_withtag("legend-focus"))
        legend.event_generate("<KeyPress-space>")
        self.root.update()
        self.assertNotIn("income", app.disabledSummaryKinds)
        self.assertTrue(chart.chart.find_withtag("income"))
        legend.event_generate("<KeyPress-Down>")
        legend.event_generate("<KeyPress-Return>")
        self.root.update()
        self.assertEqual([app.table.set(item, "description") for item in app.table.get_children()], ["Coffee"])
        with patch("Expenses.colorchooser.askcolor", return_value=((1, 2, 3), "#2468ac")):
            clickLegend(2, "legend-color", 3000, double=True)
        self.assertEqual(chart.legendColors["profit"], "#2468ac")
        self.assertEqual(self.connection.execute(
            "SELECT value FROM app_settings WHERE key = 'general_color_profit'").fetchone()[0], "#2468ac")
        clickLegend(1, "legend-name", 4000)
        self.assertEqual([app.table.set(item, "description") for item in app.table.get_children()], ["Coffee"])
        app.monthlyTabs.select(app.expenseCategoryChart)
        self.root.update()
        expenseLegend = app.expenseCategoryChart.legend
        self.assertTrue(expenseLegend.winfo_ismapped())
        self.assertIn("Food", [expenseLegend.itemcget(item, "text")
                               for item in expenseLegend.find_withtag("legend-name")])
        self.assertFalse(legend.winfo_ismapped())

    def testGroupSmallExpenseCategories(self):
        categories = ["Big", "Other (small)", "Boundary", "Small", None]
        rows = [("2024-01", {"Big": 5000, "Other (small)": 4000, "Boundary": 200, "Small": 30, None: 20}),
                ("2024-02", {"Big": 5000, "Other (small)": 5500, "Boundary": 200, "Small": 30, None: 20})]
        grouped, names = groupSmallCategories(rows, categories, 2)
        self.assertEqual(names, ["Big", "Other (small)", "Boundary", "Other (small) (grouped)"])
        self.assertEqual([values[names[-1]] for _, values in grouped], [50, 250])
        self.assertEqual([sum(values.values()) for _, values in grouped],
                         [sum(values.values()) for _, values in rows])
        self.assertEqual(groupSmallCategories([("2024-01", {"Big": 1000, "Small": 1})], ["Big", "Small"])[1],
                         ["Big", "Other (small)"])
        self.assertEqual(groupSmallCategories([("2024-01", {"Big": 0, "Small": 0})], ["Big", "Small"])[1],
                         ["Big", "Small"])
        yearlyRows = [(f"2024-{month:02}", {"Main": 1000000, "Rent": 67000, "Small 1": 10, "Small 2": 20}
                       if month == 10 else {"Main": 1000000, "Small 1": 10, "Small 2": 20})
                      for month in range(1, 13)]
        yearlyGrouped, yearlyNames = groupSmallCategories(
            yearlyRows, ["Main", "Rent", "Small 1", "Small 2"], 2)
        self.assertIn("Rent", yearlyNames)
        self.assertEqual(yearlyGrouped[9][1]["Rent"], 67000)
        perMonth, perNames, members, groupedName = groupSmallCategories(
            [
                ("2024-01", {"A": 99, "B": 1}),
                ("2024-02", {"A": 50, "B": 50}),
            ],
            ["A", "B"], 10, includeMembers=True)
        self.assertIn(groupedName, perNames)
        self.assertEqual(members["2024-01"], {"B"})
        self.assertEqual(members["2024-02"], set())
        chart = ExpenseCategoryChart(self.root)
        chart.pack(fill="both", expand=True)
        self.root.geometry("600x300")
        self.root.deiconify()
        self.root.update()
        chart.dateDescending = False
        chart.setRows(rows, categories)
        self.assertEqual(
            chart.displayCategories,
            ["Big", "Other (small)", "Other (small) (grouped)"])
        self.assertEqual(chart.legendCategories()[-2:], ["Small", None])
        chart.smallPercentageText.set("2")
        chart.applySmallPercentage()
        self.assertEqual(chart.displayCategories, names)
        self.assertEqual(len(chart.chart.find_withtag("category-bar")), 7)
        groupedBar = next(
            item for item in chart.chart.find_withtag("category-bar")
            if chart.barDetails[item][3] == "Other (small) (grouped)")
        groupedBounds = chart.chart.coords(groupedBar)
        for item in chart.chart.find_withtag("category-bar"):
            if item != groupedBar and chart.barDetails[item][2] == "2024-01":
                self.assertLessEqual(groupedBounds[1],
                                     chart.chart.coords(item)[1])
        self.assertEqual(
            chart.chart.itemcget(groupedBar, "fill"), "#b7b7b7")
        with patch.object(chart, "barAt", return_value=groupedBar), \
             patch.object(chart, "showBarDetails"), \
             patch.object(chart, "showGroupedCategoryDetails") as details:
            chart.activateChart(Mock())
        details.assert_not_called()
        chart.groupSmallOption.invoke()
        self.assertEqual(chart.displayCategories, categories)
        self.assertEqual(chart.displayRows, rows)
        self.assertEqual(len(chart.chart.find_withtag("category-bar")), 10)
        chart.groupSmallOption.invoke()
        self.assertEqual(chart.displayRows, grouped)
        chart.smallPercentageText.set("invalid")
        with patch("showExpenseCategories.messagebox.showerror") as error:
            chart.applySmallPercentage()
        error.assert_called_once()
        self.assertEqual(chart.smallPercentageText.get(), "2")
        self.assertEqual(chart.displayRows, grouped)
        chart.destroy()

    def testExpenseChartUsesEditableComfortableAxisMaximum(self):
        values = [10000, 11000, 12000, 12500, 13000, 14000, 80000, 90000]
        self.assertLess(comfortableAxisMaximum(values), 80000)
        chart = ExpenseCategoryChart(self.root)
        chart.setRows(
            [(f"2024-{index:02}", {"Bills": value})
             for index, value in enumerate(values, 1)],
            ["Bills"])
        self.assertLess(parseBankAmount(chart.axisMaximumText.get()), 80000)
        chart.axisMaximumText.set("100,00 €")
        chart.applyAxisMaximum()
        self.assertEqual(chart.axisMaximumOverride, 10000)
        self.assertTrue(chart.chart.find_withtag("axis-clipped"))
        chart.resetAxisMaximum()
        self.assertIsNone(chart.axisMaximumOverride)
        chart.destroy()

    def testLegendDisabledKindsPersistAndUpdateReports(self):
        saveMovement(self.connection, "2024-01-01", "Ingreso", "Income", "10")
        saveMovement(self.connection, "2024-01-02", "Gasto", "Food", "3")
        with self.connection:
            self.connection.execute("INSERT INTO concepts (name) VALUES ('Food')")
            self.connection.execute("UPDATE concept_categories SET category = 'Food' WHERE description = 'Food'")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        self.assertEqual(
            app.tableFilter.compactSummary.get(),
            "Items: 2  |  Shown: 2  |  Selected: 0"
            "  |  Sum: 0,00 €")
        app.expenseCategoryChart.disabledCategories.add("Food")
        app.toggleExpenseCategory()
        self.assertEqual(app.monthlyTable.categories, [])
        self.assertEqual(app.monthlyTable.rows, [("2024-01", 1000, 0)])
        self.assertIn("Expenses: 3,00 €", app.summary.get())
        app.toggleGeneralSummaryKind("income")
        self.assertNotIn("income", app.monthlyTable.table["columns"])
        self.assertIn("Income: 10,00 €", app.summary.get())
        self.assertIn("Profit: 7,00 €", app.summary.get())
        reopened = Application(self.root, self.connection)
        self.assertEqual(reopened.disabledExpenseCategories, {"Food"})
        self.assertEqual(reopened.disabledSummaryKinds, {"income"})
        reopened.selectGeneralCategoryMovements("No category", set())
        self.assertIn("Items: 0", reopened.tableFilter.selectionSummary.get())
        self.assertIn("Selected: 0", reopened.tableFilter.selectionSummary.get())

    def testExpenseBarSelectionIgnoresUncheckedMonthTicks(self):
        saveMovement(self.connection, "2024-01-01", "Gasto", "January food", "3")
        saveMovement(self.connection, "2024-02-01", "Gasto", "February food", "4")
        saveMovement(self.connection, "2024-02-02", "Ingreso", "Income", "9")
        with self.connection:
            self.connection.execute("INSERT INTO concepts (name) VALUES ('Food')")
            self.connection.execute(
                "UPDATE concept_categories SET category = 'Food' "
                "WHERE description LIKE '%food'")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        app.selectedMonths.add("2024-01")
        app.selectMonthlyCategory("2024-02", "Food", {"Food"})
        self.assertEqual(
            [app.table.set(item, "description")
             for item in app.table.get_children()],
            ["February food"])
        self.assertIn("Items: 1", app.tableFilter.selectionSummary.get())

    def testMovementChartSelectionUsesMainTableAndAllRestoresPeriod(self):
        for day, kind, description in (
                ("2024-01-05", "Gasto", "January"),
                ("2024-02-05", "Gasto", "February"),
                ("2024-02-06", "Ingreso", "Pay"),
                ("2024-03-05", "Ingreso", "Outside")):
            saveMovement(self.connection, day, kind, description, "10")
        app = Application(self.root, self.connection)
        app.periodStart.set("2024-01-01")
        app.periodEnd.set("2024-02-29")
        app.applyPeriod()
        names = [app.tabs.tab(tab, "text") for tab in app.tabs.tabs()]
        self.assertIn("Movements", names)
        self.assertNotIn("MovementsSelected", names)
        app.toggleGeneralSummaryKind("income")
        app.selectedMonths.add("2024-01")
        app.selectMonthlyMovements("2024-02", "Gasto", "Expenses")
        self.assertEqual(app.tabs.select(), str(app.listFrame))
        self.assertEqual([app.table.set(row, "description")
                          for row in app.table.get_children()], ["February"])
        app.refresh()
        self.assertEqual([app.table.set(row, "description")
                          for row in app.table.get_children()], ["February"])
        app.tabs.select(app.monthlyFrame)
        app.tabs.select(app.listFrame)
        self.assertEqual([app.table.set(row, "description")
                          for row in app.table.get_children()], ["February"])
        app.tableFilter.setColumnFilter("description", {"February"})
        app.tableFilter.text.set("February")
        button = next(widget for widget in app.buttons.winfo_children()
                      if isinstance(widget, ttk.Button) and widget.cget("text") == "All")
        button.invoke()
        self.assertEqual({app.table.set(row, "description")
                          for row in app.table.get_children()}, {"January", "February", "Pay"})
        self.assertEqual(app.period, ("2024-01-01", "2024-02-29"))
        app.refresh()
        self.assertEqual({app.table.set(row, "description")
                          for row in app.table.get_children()}, {"January", "February", "Pay"})

    def testMovementScopeChangeKeepsInvalidEdit(self):
        saveMovement(self.connection, "2024-01-05", "Gasto", "January", "10")
        saveMovement(self.connection, "2024-02-05", "Gasto", "February", "10")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        app.selectMonthMovements("2024-01")
        with patch.object(app, "finishMovementAmountEdit", return_value=False):
            app.showAllMovements()
            app.selectMonthMovements("2024-02")
        self.assertTrue(app.movementScopeActive)
        self.assertEqual(app.selectedMonth, "2024-01")
        self.assertEqual([app.table.set(row, "description")
                          for row in app.table.get_children()], ["January"])

    def testDeleteSelectedChartMovementKeepsScopeUntilAll(self):
        saveMovement(self.connection, "2024-01-05", "Gasto", "January", "10")
        saveMovement(self.connection, "2024-02-05", "Gasto", "February", "10")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        app.selectMonthMovements("2024-02")
        app.table.selection_set(app.table.get_children())
        with patch("Expenses.messagebox.askyesno", return_value=True):
            app.deleteMovement()
        self.assertEqual(app.table.get_children(), ())
        self.assertTrue(app.movementScopeActive)
        app.showAllMovements()
        self.assertEqual([app.table.set(row, "description")
                          for row in app.table.get_children()], ["January"])

    def testEditMovementCategoryInChartScope(self):
        saveMovement(self.connection, "2024-01-05", "Gasto", "Coffee", "10")
        with self.connection:
            self.connection.executemany("INSERT INTO concepts (name) VALUES (?)", [("Food",), ("Travel",)])
            self.connection.execute(
                "UPDATE concept_categories SET category = 'Food' WHERE description = 'Coffee'")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        app.selectMonthlyMovements("2024-01", "Gasto", "Food", {"Food"})
        item = app.table.get_children()[0]
        with patch.object(app.table, "bbox", return_value=(0, 0, 120, 22)):
            self.assertTrue(app.openMovementCategory(app.table, item))
            app.movementCategoryEditors[app.table].set("Travel")
            self.assertTrue(app.finishMovementCategoryEdit())
        self.assertEqual(app.table.get_children(), ())
        app.showAllMovements()
        self.assertEqual(app.table.set(item, "category"), "Travel")

    def testAllSavesMovementEditBeforeRestoringPeriod(self):
        saveMovement(self.connection, "2024-01-05", "Gasto", "January", "10")
        saveMovement(self.connection, "2024-02-05", "Gasto", "February", "10")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        app.selectMonthMovements("2024-02")
        item = app.table.get_children()[0]
        with patch.object(app.table, "bbox", return_value=(0, 0, 120, 22)):
            app.openMovementAmount(app.table, item)
            editor = app.movementAmountEditors[app.table]
            editor.delete(0, "end")
            editor.insert(0, "12")
            app.showAllMovements()
        self.assertIsNone(app.movementAmountEdit)
        self.assertEqual(len(app.table.get_children()), 2)
        self.assertEqual(self.connection.execute(
            "SELECT cents FROM movements WHERE description = 'February'").fetchone(), (1200,))

    def testOpeningCategoryFinishesPreviousMovementAmountEdit(self):
        for _ in range(2):
            saveMovement(self.connection, "2024-01-05", "Gasto", "Coffee", "10")
        saveMovement(self.connection, "2024-01-06", "Gasto", "Tea", "10")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        item = next(row for row in app.table.get_children()
                    if app.table.set(row, "description") == "Tea")
        with patch.object(app.table, "bbox", return_value=(0, 0, 120, 22)):
            app.openMovementAmount(app.table, item)
            editor = app.movementAmountEditors[app.table]
            editor.delete(0, "end")
            editor.insert(0, "invalid")
        duplicate = app.duplicatesTable.get_children()[0]
        with patch.object(app.duplicatesTable, "bbox", return_value=(0, 0, 120, 22)):
            self.assertFalse(app.openMovementCategory(app.duplicatesTable, duplicate))
            self.assertIsNotNone(app.movementAmountEdit)
            self.assertIsNone(app.movementCategoryEdit)
            editor.delete(0, "end")
            editor.insert(0, "12")
            self.assertTrue(app.openMovementCategory(app.duplicatesTable, duplicate))
        self.assertIsNone(app.movementAmountEdit)
        self.assertIsNotNone(app.movementCategoryEdit)
        self.assertEqual(self.connection.execute(
            "SELECT cents FROM movements WHERE id = ?", (int(item),)).fetchone(), (1200,))
        app.cancelMovementCategoryEdit()

    def testMovementCategoryPopupFocusKeepsEditorOpen(self):
        saveMovement(self.connection, "2024-01-05", "Gasto", "Coffee", "10")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        self.root.geometry("1200x800")
        self.root.deiconify()
        self.root.update()
        self.root.focus_force()
        item = app.table.get_children()[0]
        with patch.object(app.table, "bbox", return_value=(0, 0, 120, 22)):
            self.assertTrue(app.openMovementCategory(app.table, item))
        session = app.movementCategoryEdit
        editor = app.movementCategoryEditors[app.table]
        editor.focus_force()
        self.root.update()
        app.postMovementCategory(session)
        self.root.update()
        popup = editor.tk.call("ttk::combobox::PopdownWindow", editor)
        listbox = f"{popup}.f.l"
        editor.tk.call("focus", "-force", listbox)
        self.assertEqual(str(editor.tk.call("focus")), listbox)
        app.finishMovementCategoryFocus(editor, session)
        self.assertIs(app.movementCategoryEdit, session)
        app.cancelMovementCategoryEdit()

    def testChartSelectionKeepsPeriodSummary(self):
        saveMovement(
            self.connection, "2024-01-01", "Gasto",
            "January", "3")
        saveMovement(
            self.connection, "2024-02-01", "Gasto",
            "February", "4")
        saveMovement(
            self.connection, "2024-02-02", "Ingreso",
            "Income", "9")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        app.selectMonthlyMonth("2024-01")
        self.assertIn("Income: 9,00 €", app.summary.get())
        self.assertIn("Expenses: 7,00 €", app.summary.get())
        self.assertIn("Profit: 2,00 €", app.summary.get())
        app.selectMonthlyMonth("2024-02")
        self.assertIn("Income: 9,00 €", app.summary.get())
        self.assertIn("Expenses: 7,00 €", app.summary.get())
        self.assertIn("Profit: 2,00 €", app.summary.get())

    def testUncategorizedExpenseBarShowsMatchingMovements(self):
        saveMovement(self.connection, "2024-01-01", "Gasto", "Unknown expense", "3")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        chart = app.expenseCategoryChart
        bar = next(item for item in chart.chart.find_withtag("category-bar")
                   if chart.barDetails[item][3] is None)
        with patch.object(chart, "barAt", return_value=bar), \
             patch.object(chart, "showBarDetails"):
            chart.activateChart(Mock())
        self.assertEqual(
            [app.table.set(item, "description")
             for item in app.table.get_children()],
            ["Unknown expense"])

    def testMonthlyCategoryValueOpensItsMovementLines(self):
        saveMovement(self.connection, "2024-01-01", "Gasto", "Food one", "3")
        saveMovement(self.connection, "2024-01-02", "Gasto", "Food two", "4")
        saveMovement(self.connection, "2024-02-01", "Gasto", "Other", "5")
        with self.connection:
            self.connection.execute("INSERT INTO concepts (name) VALUES ('Food')")
            self.connection.execute(
                "UPDATE concept_categories SET category = 'Food' "
                "WHERE description LIKE 'Food %'")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        categoryColumn = app.monthlyTable.table["columns"][
            len(("month", "income", "expenses", "profit"))]
        categoryItem = next(
            item for item in app.monthlyTable.table.get_children()
            if app.monthlyTable.fixedColumn.set(item, "fixed") == "2024-01")
        event = Mock(
            widget=app.monthlyTable.table,
            x=0, y=0, state=0)
        with patch.object(app.monthlyTable.table, "identify_region",
                          return_value="cell"), \
             patch.object(app.monthlyTable.table, "identify_row",
                          return_value=categoryItem), \
             patch.object(app.monthlyTable.table, "identify_column",
                          return_value=(
                              f"#{app.monthlyTable.table['columns'].index(categoryColumn) + 1}")), \
             patch.object(app.monthlyTable.table, "column",
                          return_value=categoryColumn):
            app.monthlyTable.selectCategoryCell(event)
        self.assertEqual(
            {app.table.set(item, "description")
             for item in app.table.get_children()},
            {"Food one", "Food two"})
        self.assertIn("2024-01", app.movementScopeMessage.get())

        table = app.monthlyTable.table
        self.root.deiconify()
        app.tabs.select(app.monthlyFrame)
        self.root.update()
        bounds = table.bbox(categoryItem, categoryColumn)
        x = bounds[0] + bounds[2] // 2
        y = bounds[1] + bounds[3] // 2
        for _ in range(2):
            table.event_generate("<Button-1>", x=x, y=y)
            table.event_generate("<ButtonRelease-1>", x=x, y=y)
        self.root.update()
        self.assertEqual(app.tabs.select(), str(app.listFrame))
        self.assertEqual(
            {app.table.set(item, "description")
             for item in app.table.get_children()},
            {"Food one", "Food two"})

    def testEmptyExplicitCategorySelectionDoesNotShowAllMovements(self):
        saveMovement(self.connection, "2024-01-01", "Gasto", "Food", "3")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        app.selectMonthlyCategory("2024-02", "Food", {"Food"})
        self.assertEqual(app.table.get_children(), ())

    def testCategoryBarsOrderedByMonthlyAmount(self):
        chart = ExpenseCategoryChart(self.root)
        chart.dateDescending = False
        chart.fixedCategoryOrder.set(False)
        chart.pack(fill="both", expand=True)
        self.root.geometry("600x300")
        self.root.deiconify()
        self.root.update()
        chart.setRows([("2024-01", {"A": 200, "B": 900, "C": 400}),
                       ("2024-02", {"A": 800, "B": 0, "C": 200})], ["A", "B", "C"])
        chart.stackedOption.invoke()
        for stacked in (False, True):
            if stacked: chart.stackedOption.invoke()
            separators = chart.chart.find_withtag("month-separator")
            self.assertEqual(len(separators), 0 if stacked else 1)
            if separators:
                x1, y1, x2, y2 = chart.chart.coords(separators[0])
                self.assertEqual(x1, x2)
                self.assertGreater(y1, 12)
                self.assertLess(y2, chart.chart.winfo_height() - 44)
            bars = chart.chart.find_withtag("category-bar")
            labels = chart.chart.find_withtag("category-value")
            self.assertEqual([chart.chart.itemcget(item, "text") for item in labels],
                             ["9", "4", "2", "8", "2"])
            self.assertEqual([chart.chart.itemcget(item, "fill") for item in bars],
                             [categoryColor(i) for i in (1, 2, 0, 0, 2)])
        chart.fixedCategoryOrder.set(True)
        chart.drawChart()
        bars = chart.chart.find_withtag("category-bar")
        self.assertEqual([chart.chart.itemcget(item, "fill") for item in bars],
                         [categoryColor(i) for i in (0, 1, 2, 0, 2)])
        chart.fixedCategoryOrder.set(False)
        chart.drawChart()
        self.root.update()
        chart.chart.xview_moveto(0)
        self.root.update()
        x1, y1, x2, y2 = chart.chart.coords(chart.chart.find_withtag("category-bar")[0])
        x = int((x1 + x2) / 2 - chart.chart.canvasx(0))
        y = int((y1 + y2) / 2 - chart.chart.canvasy(0))
        chart.chart.event_generate("<Motion>", x=x, y=y)
        self.root.update()
        self.assertEqual(chart.tooltipLabel.cget("text"), "B: 9,00 €")
        chart.chart.event_generate("<Leave>")
        self.assertEqual(chart.tooltip.state(), "withdrawn")
        chart.destroy()

    def testUngroupedSmallExpenseCategoriesStayOnTopByPercentage(self):
        chart = ExpenseCategoryChart(self.root)
        chart.pack(fill="both", expand=True)
        self.root.geometry("600x300")
        self.root.deiconify()
        self.root.update()
        chart.groupSmallOption.invoke()
        chart.smallPercentageText.set("2")
        chart.applySmallPercentage()
        chart.setRows([
            ("2024-01", {"Large": 10000, "Small": 100}),
            ("2024-02", {"Large": 0, "Small": 10000}),
        ], ["Large", "Small"])
        bars = {
            chart.barDetails[item][3]: item
            for item in chart.chart.find_withtag("category-bar")
            if chart.barDetails[item][2] == "2024-01"
        }
        self.assertLess(chart.chart.coords(bars["Small"])[1],
                        chart.chart.coords(bars["Large"])[1])
        self.assertNotEqual(chart.chart.itemcget(bars["Small"], "fill"), "#b7b7b7")
        chart.smallPercentageText.set("0")
        chart.applySmallPercentage()
        bars = {
            chart.barDetails[item][3]: item
            for item in chart.chart.find_withtag("category-bar")
            if chart.barDetails[item][2] == "2024-01"
        }
        self.assertGreater(chart.chart.coords(bars["Small"])[1],
                           chart.chart.coords(bars["Large"])[1])
        chart.destroy()

    def testExpenseChartLabelsPersistInSelectedConcepts(self):
        saveMovement(self.connection, "2024-10-01", "Gasto", "Shelves", "670")
        with self.connection:
            self.connection.execute("INSERT INTO concepts (name) VALUES ('Works')")
            self.connection.execute(
                "UPDATE concept_categories SET category = 'Works' WHERE description = 'Shelves'")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        chart = app.expenseCategoryChart
        chart.setRows([("2024-10", {"Works": 67000})], ["Works"])
        bar = chart.chart.find_withtag("category-bar")[0]
        event = Mock(x_root=0, y_root=0)
        with patch.object(chart, "barAt", return_value=bar), \
             patch("showExpenseCategories.simpledialog.askstring",
                   return_value="ObraEstanteriasPueblo"):
            chart.editBarLabel(event)
            key = chart.barLabelKey("2024-10", "Works")
            self.assertEqual(chart.barLabels[key], "ObraEstanteriasPueblo")
        bar = chart.chart.find_withtag("category-bar")[0]
        with patch.object(chart, "barAt", return_value=bar):
            chart.activateChart(event)
        self.assertEqual(
            app.table.set(app.table.get_children()[0], "description"),
            "Shelves (ObraEstanteriasPueblo)")
        reopened = Application(self.root, self.connection)
        self.assertEqual(
            reopened.expenseCategoryChart.barLabels[key], "ObraEstanteriasPueblo")

    def testReducedConceptsRulesAndCategories(self):
        for description in ("Amazon prime ID1", "AMAZON ID2", "Amazon visa", "Other"):
            saveMovement(self.connection, "2024-01-01", "Gasto", description, "1")
        app = Application(self.root, self.connection)
        self.assertTrue(app.reducedConcepts.get())
        self.assertTrue(app.activeReducedConcepts)
        app.reducedConceptsOption.invoke()
        app.setRecentPeriod(0)
        with self.connection:
            self.connection.execute("UPDATE concept_categories SET category = 'Food' WHERE description = 'Amazon prime ID1'")
        app.refresh()
        view = ConceptRulesView(self.root, lambda: app.connection, app.refresh)
        view.pattern.set("visa")
        view.replacement.set("Card")
        view.add()
        self.assertEqual([view.table.set(item, "id") for item in view.table.get_children()], ["1", "2"])
        app.tabs.select(app.uniqueFrame)
        self.root.deiconify()
        self.root.update()
        self.assertEqual(
            app.conceptsCount.get(),
            " |  Concepts: 4  |  Used: 4  |  Reduced: 3  |  Uncategorized: 3")
        app.reducedConceptsOption.invoke()
        self.root.update()
        self.assertEqual(set(app.conceptItems), {"Amazon", "Amazon visa", "Other"})
        self.assertEqual(
            app.conceptsCount.get(),
            " |  Concepts: 4  |  Used: 4  |  Reduced: 3  |  Uncategorized: 3")
        app.conceptsFilter.text.set("Other")
        self.assertEqual(
            app.conceptsCount.get(),
            " |  Concepts: 4  |  Used: 4  |  Reduced: 3  |  Uncategorized: 3")
        app.conceptsFilter.text.set("")
        self.assertEqual(
            app.conceptsCount.get(),
            " |  Concepts: 4  |  Used: 4  |  Reduced: 3  |  Uncategorized: 3")
        app.conceptsTable.selection_set(app.conceptItems["Amazon"])
        self.root.update()
        self.assertEqual(app.categoryValue.get(), "<Multiple>")
        self.assertEqual(
            app.conceptsFilter.compactSummary.get(), "Selected: 1")
        self.assertTrue(app.saveCategory())
        self.assertEqual(self.connection.execute("SELECT category FROM concept_categories WHERE description = 'AMAZON ID2'").fetchone(), ("",))
        app.categoryValue.set("Shopping")
        self.assertTrue(app.saveCategory())
        self.assertEqual(dict(self.connection.execute("SELECT description, category FROM concept_categories")), {
            "Amazon prime ID1": "Shopping", "AMAZON ID2": "Shopping", "Amazon visa": "", "Other": "",
        })
        self.assertEqual(app.table.set("1", "category"), "Shopping")
        self.assertEqual(app.table.set("2", "category"), "Shopping")
        with self.connection:
            self.connection.execute("INSERT INTO concepts (name) VALUES ('Amazon')")
        saveMovement(self.connection, "2024-01-02", "Gasto", "Amazon ID3", "1")
        app.refresh()
        self.assertEqual(self.connection.execute("SELECT category FROM concept_categories WHERE description = 'Amazon ID3'").fetchone(), ("",))
        self.assertEqual(self.connection.execute("SELECT category FROM concept_categories WHERE description = 'AMAZON ID2'").fetchone(), ("Shopping",))
        app.reducedConceptsOption.invoke()
        self.assertEqual(set(app.conceptItems), {"Amazon prime ID1", "AMAZON ID2", "Amazon visa", "Other", "Amazon ID3"})
        self.assertEqual(
            app.conceptsCount.get(),
            " |  Concepts: 5  |  Used: 5  |  Reduced: 3  |  Uncategorized: 3")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "rules.sqlite3"
            target = sqlite3.connect(path)
            self.connection.backup(target)
            target.close()
            reopened = openExistingDatabase(path)
            try:
                self.assertEqual(reopened.execute("SELECT id, pattern, replacement FROM concept_reduction_rules ORDER BY id").fetchall(),
                                 [(1, "amazon", "Amazon"), (2, "visa", "Card")])
            finally:
                reopened.close()
        view.window.destroy()

    def testExistingDatabaseCreatesConcepts(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "old.sqlite3"
            connection = sqlite3.connect(path)
            with connection:
                connection.execute("CREATE TABLE movements (id INTEGER PRIMARY KEY, date TEXT NOT NULL, type TEXT NOT NULL, description TEXT NOT NULL, cents INTEGER NOT NULL)")
                connection.execute("INSERT INTO movements VALUES (1, '2024-01-01', 'Gasto', 'Old', 100)")
                connection.execute("CREATE TABLE concept_categories (description TEXT PRIMARY KEY, category TEXT NOT NULL)")
                connection.execute("CREATE TABLE concept_reduction_rules (id INTEGER PRIMARY KEY, pattern TEXT NOT NULL, replacement TEXT NOT NULL)")
                connection.execute("INSERT INTO concept_reduction_rules VALUES (7, 'old', 'Old')")
                connection.execute("INSERT INTO concept_categories VALUES ('Old', 'Food')")
            connection.close()
            connection = openExistingDatabase(path)
            try:
                self.assertEqual(connection.execute("SELECT description, category FROM concept_categories").fetchall(), [("Old", "Food")])
                self.assertEqual(connection.execute("SELECT name FROM concepts").fetchall(), [("Food",)])
                self.assertEqual(connection.execute("SELECT category FROM concept_reduction_rules WHERE id = 7").fetchone(), ("",))
                with connection:
                    connection.execute("UPDATE movements SET description = 'New' WHERE id = 1")
                self.assertEqual(dict(connection.execute("SELECT description, category FROM concept_categories")), {"Old": "Food", "New": ""})
                self.assertEqual(connection.execute("SELECT pattern, replacement FROM concept_reduction_rules ORDER BY id").fetchall(),
                                 [("old", "Old"), ("amazon", "Amazon")])
                with connection:
                    connection.execute("DELETE FROM concept_reduction_rules")
            finally:
                connection.close()
            connection = openExistingDatabase(path)
            try:
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM concept_reduction_rules").fetchone()[0], 0)
            finally:
                connection.close()

    def testExpensesAndDynamicTabsSynchronize(self):
        app = Application(self.root, self.connection)
        self.root.deiconify()
        self.root.update()
        self.assertEqual(app.tabs.index(app.monthlyFrame), app.tabs.index(app.listFrame) + 1)
        def clickTab(notebook, frame):
            for y in range(30):
                for x in range(notebook.winfo_width()):
                    try:
                        if notebook.tabs()[notebook.index(f"@{x},{y}")] != str(frame): continue
                    except tk.TclError:
                        continue
                    notebook.event_generate("<ButtonPress-1>", x=x, y=y)
                    notebook.event_generate("<ButtonRelease-1>", x=x, y=y)
                    self.root.update()
                    return
            self.fail("Tab not found")

        app.tabs.select(app.projectsFrame)
        self.root.update()
        app.monthlyTabs.select(app.expenseCategoryChart)
        self.root.update()
        self.assertEqual(app.tabs.select(), str(app.monthlyFrame))
        app.monthlyTabs.select(app.projectChart)
        self.root.update()
        self.assertEqual(app.tabs.select(), str(app.projectsFrame))
        app.tabs.select(app.monthlyFrame)
        self.root.update()
        self.assertEqual(app.monthlyTabs.select(), str(app.expenseCategoryChart))
        app.tabs.select(app.listFrame)
        self.root.update()
        self.assertEqual(app.monthlyTabs.select(), str(app.expenseCategoryChart))
        app.monthlyTabs.select(app.monthlyChart)
        self.root.update()
        self.assertEqual(app.tabs.select(), str(app.listFrame))
        app.tabs.select(app.monthlyFrame)
        self.root.update()
        app.monthlyTabs.select(app.monthlyChart)
        self.root.update()
        clickTab(app.tabs, app.monthlyFrame)
        self.assertEqual(app.monthlyTabs.select(), str(app.expenseCategoryChart))
        app.tabs.select(app.listFrame)
        self.root.update()
        clickTab(app.monthlyTabs, app.expenseCategoryChart)
        self.assertEqual(app.tabs.select(), str(app.monthlyFrame))

    def testMonthlySummaryTableAndChart(self):
        for day, kind, description, amount in (
            ("2025-12-10", "Ingreso", "Income", "100"),
            ("2026-01-03", "Gasto", "Expense", "12,50"),
            ("2026-01-03", "Gasto", "Expense", "12,50"),
            ("2026-01-04", "Ingreso", "Refund", "7"),
            ("2026-01-05", "Ahorro", "Savings", "5"),
        ):
            saveMovement(self.connection, day, kind, description, amount)
        with self.connection:
            self.connection.execute("UPDATE movements SET account = 'Visa' WHERE description = 'Refund'")
            self.connection.execute("INSERT INTO movements (date, type, description, cents) VALUES ('2026-01-06', 'Ajuste de saldo', 'Adjustment', -100)")
        with self.connection:
            self.connection.execute(
                "INSERT INTO app_settings (key, value) VALUES ('view_dateDescending', 'false')")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        before = getMovements(self.connection)
        app.tableFilter.text.set("not present")
        self.root.geometry("720x440")
        self.root.deiconify()
        self.root.update()
        table = app.monthlyTable.table
        chart = app.monthlyChart.chart
        self.assertEqual([table.item(item, "values") for item in table.get_children()],
                         [("2025-12", "100,00 €", "100,00 €", "0,00 €", "0,00 €"), ("2026-01", "-18,00 €", "7,00 €", "25,00 €", "25,00 €")])
        self.assertEqual(len(chart.find_withtag("income")), 2)
        self.assertEqual(len(chart.find_withtag("expenses")), 2)
        profit = chart.find_withtag("profit")
        self.assertEqual(len(profit), 2)
        zero = chart.coords(chart.find_withtag("zero")[0])[1]
        self.assertLess(chart.coords(profit[0])[1], zero)
        self.assertAlmostEqual(chart.coords(profit[0])[3], zero)
        self.assertAlmostEqual(chart.coords(profit[1])[1], zero)
        self.assertGreater(chart.coords(profit[1])[3], zero)
        self.assertAlmostEqual((zero - chart.coords(profit[0])[1]) / (chart.coords(profit[1])[3] - zero), 100 / 18)
        self.assertGreater(chart.coords(chart.find_withtag("income")[1])[1],
                           chart.coords(chart.find_withtag("expenses")[1])[1])
        self.assertTrue(chart.winfo_ismapped())
        self.assertGreaterEqual(chart.winfo_height(), 80)
        self.assertTrue(app.table.winfo_ismapped())
        self.assertGreaterEqual(app.table.winfo_height(), 40)
        self.assertLessEqual(app.summaryLabel.winfo_width(), app.tabs.winfo_width() + 4)
        oldChartHeight = app.monthlyTabs.winfo_height()
        x, y = app.panes.sash_coord(0)
        app.panes.sash_place(0, x, y + 30)
        self.root.update()
        self.assertGreater(app.monthlyTabs.winfo_height(), oldChartHeight)
        app.tabs.select(app.monthlyFrame)
        self.root.update()
        self.assertTrue(table.winfo_ismapped())
        self.assertGreater(table.winfo_height(), 30)
        self.assertFalse(any(isinstance(child, tk.Toplevel) and child.winfo_ismapped()
                             for child in self.root.winfo_children()))
        self.assertEqual(getMovements(self.connection), before)
        saveMovement(self.connection, "2026-01-08", "Ingreso", "New", "3")
        app.refresh()
        self.assertEqual(table.item(table.get_children()[1], "values"), ("2026-01", "-15,00 €", "10,00 €", "25,00 €", "25,00 €"))

    def testMonthlyTableTransposition(self):
        view = MonthlyTotalsTable(self.root)
        view.monthDescending = False
        view.setRows([("2024-01", 10000, 1500), ("2024-02", 0, 500)])
        view.setCategories([("2024-01", {"Food": 1000, None: 500}), ("2024-02", {"Food": 500})], ["Food", None])
        self.assertTrue(view.showCategories.get())
        view.categoriesOption.invoke()
        view.monthsInRowsOption.invoke()
        table = view.table
        self.assertEqual([table.heading(column, "text").split(" ▾")[0] for column in table["columns"]], ["Item", "2024-01", "2024-02"])
        self.assertEqual([table.item(item, "values") for item in table.get_children()], [
            ("Profit", "85,00 €", "-5,00 €"),
            ("Income", "100,00 €", "0,00 €"),
            ("Expenses", "15,00 €", "5,00 €"),
        ])
        view.categoriesOption.invoke()
        self.assertEqual([table.item(item, "values") for item in table.get_children()][3:], [
            ("Food", "10,00 €", "5,00 €"), ("Uncategorized", "5,00 €", "0,00 €"),
        ])
        view.setCategories([("2024-01", {"Food": 1500}), ("2024-02", {"Food": 500})], ["Food"])
        self.assertEqual(table.item(table.get_children()[3], "values"), ("Food", "15,00 €", "5,00 €"))
        view.monthsInRowsOption.invoke()
        self.assertEqual([table.heading(column, "text").split(" ▾")[0] for column in table["columns"]],
                         ["Month", "Profit", "Income", "Expenses", "Food"])
        self.assertEqual(table.item(table.get_children()[0], "values"),
                         ("2024-01", "85,00 €", "100,00 €", "15,00 €", "15,00 €"))
        view.monthsInRowsOption.invoke()
        view.setRows([])
        self.assertEqual(table.get_children(), ())
        self.assertEqual(view.message.get(), "No income or expenses.")
        view.destroy()

    def testChartAndMonthlyClicksShowMovements(self):
        for day, kind, description, amount in (
            ("2024-01-01", "Ingreso", "Income", "100"),
            ("2024-01-02", "Gasto", "Big", "100"),
            ("2024-01-03", "Gasto", "Small", "1"),
            ("2024-01-04", "Gasto", "Unknown", "1"),
            ("2024-01-05", "Ahorro", "Savings", "3"),
            ("2024-02-01", "Gasto", "Small", "1"),
        ):
            saveMovement(self.connection, day, kind, description, amount)
        with self.connection:
            self.connection.executemany("INSERT INTO concepts (name) VALUES (?)", [("Large",), ("Minor",)])
            self.connection.executemany("UPDATE concept_categories SET category = ? WHERE description = ?",
                                        [("Large", "Big"), ("Minor", "Small")])
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        self.root.geometry("1000x800")
        self.root.deiconify()
        self.root.update()
        def chartClick(chart, item, time, double=False):
            x1, y1, x2, y2 = chart.bbox(item)
            x = int((x1 + x2) / 2 - chart.canvasx(0))
            y = int((y1 + y2) / 2 - chart.canvasy(0))
            for offset in ((0, 100) if double else (0,)):
                chart.event_generate("<ButtonPress-1>", x=x, y=y, time=time + offset)
                chart.event_generate("<ButtonRelease-1>", x=x, y=y, time=time + offset + 10)
            self.root.update()
        def descriptions():
            return {app.table.set(item, "description") for item in app.table.get_children()}
        chart = app.monthlyChart.chart
        monthLabel = next(item for item in chart.find_withtag("month:2024-01")
                          if chart.type(item) == "text" and "value-label" not in chart.gettags(item))
        chartClick(chart, monthLabel, 100)
        self.assertEqual(app.tabs.select(), str(app.listFrame))
        self.assertEqual(descriptions(), {"Income", "Big", "Small", "Unknown", "Savings"})
        chartClick(chart, monthLabel, 300, double=True)
        self.assertEqual(app.tabs.select(), str(app.monthlyFrame))
        self.assertEqual(app.monthlyTabs.select(), str(app.expenseCategoryChart))
        self.assertEqual([row[0] for row in app.monthlyTable.rows], ["2024-01"])
        expenseChart = app.expenseCategoryChart.chart
        self.assertTrue(expenseChart.winfo_ismapped())
        checkbox = next(item for item in expenseChart.find_withtag("month:2024-02")
                        if expenseChart.type(item) == "rectangle" and "month-check" in expenseChart.gettags(item))
        chartClick(expenseChart, checkbox, 500)
        self.assertEqual([row[0] for row in app.monthlyTable.rows], ["2024-01", "2024-02"])
        self.assertEqual(len(app.monthlyTable.rows), 2)
        app.monthlyTable.monthsInRows.set(False)
        app.monthlyTable.render()
        selected = app.monthlyTable.table
        x, _, width, _ = selected.bbox(selected.get_children()[0], "month0")
        self.assertLessEqual(width, 160)
        selected.event_generate("<ButtonPress-1>", x=x + width // 2, y=10, time=750)
        selected.event_generate("<ButtonRelease-1>", x=x + width // 2, y=10, time=760)
        self.root.update()
        self.assertEqual(app.tabs.select(), str(app.monthlyFrame))
        row = next(item for item in selected.get_children() if selected.set(item, "item") == "Large")
        x, y, width, height = selected.bbox(row, "month0")
        selected.event_generate("<ButtonPress-1>", x=x + width // 2, y=y + height // 2, time=850)
        selected.event_generate("<ButtonRelease-1>", x=x + width // 2, y=y + height // 2, time=860)
        self.root.update()
        self.assertEqual(app.tabs.select(), str(app.monthlyFrame))
        app.monthlyTabs.select(app.monthlyChart)
        self.root.update()
        self.assertTrue(chart.winfo_ismapped())
        for index, (tag, expected) in enumerate((
            ("income", {"Income"}), ("expenses", {"Big", "Small", "Unknown"}),
            ("profit", {"Income", "Big", "Small", "Unknown", "Savings"}),
        )):
            item = next(item for item in chart.find_withtag(tag) if "month:2024-01" in chart.gettags(item))
            chartClick(chart, item, 1000 + index * 1000, double=True)
            self.assertEqual(descriptions(), expected)
            self.assertEqual(app.tabs.select(), str(app.listFrame))
        items = app.table.get_children()
        self.assertTrue(any(tag.startswith("__stripe") for tag in app.table.item(items[1], "tags")))
        self.assertTrue(any(line.winfo_ismapped() for line in app.table._columnLines.lines))
        self.assertEqual(app.tabs.tab(app.listFrame, "text"), "Movements")
        app.monthlyTabs.select(app.expenseCategoryChart)
        self.root.update()
        categoryChart = app.expenseCategoryChart
        self.assertEqual(categoryChart.smallPercentageText.get(), "3")
        grouped = next(item for item in categoryChart.chart.find_withtag("category-bar")
                       if categoryChart.barDetails[item][2:] == ("2024-01", "Other (small)"))
        chartClick(categoryChart.chart, grouped, 5000)
        self.assertEqual(descriptions(), {"Small", "Unknown"})
        groupedLegend = next(item for item in categoryChart.legend.find_withtag("legend-name")
                             if categoryChart.legend.itemcget(item, "text") == "Other (small)")
        chartClick(categoryChart.legend, groupedLegend, 5500)
        self.assertEqual(descriptions(), {"Small", "Unknown"})
        app.monthlyTabs.select(app.monthlyChart)
        self.root.update()
        legend = app.monthlyChart.legend
        expenseLabel = next(item for item in legend.find_withtag("legend-category:1")
                            if "legend-name" in legend.gettags(item))
        chartClick(legend, expenseLabel, 5900)
        self.assertEqual(descriptions(), {"Big", "Small", "Unknown"})
        app.tabs.select(app.monthlyFrame)
        self.root.update()
        app.monthlyTable.monthsInRows.set(True)
        app.monthlyTable.render()
        table = app.monthlyTable.table
        item = table.get_children()[0]
        x, y, width, height = table.bbox(item, "category0")
        table.event_generate("<ButtonPress-1>", x=x + width // 2, y=y + height // 2, time=6000)
        table.event_generate("<ButtonRelease-1>", x=x + width // 2, y=y + height // 2, time=6010)
        self.root.update()
        self.assertEqual(app.tabs.select(), str(app.monthlyFrame))
        self.assertEqual(descriptions(), {"Big", "Small", "Unknown"})
        self.assertEqual(len(app.monthlyTable.rows), 2)
        self.assertEqual(app.period, ("", ""))

    def testAssignCategoryToMultipleConcepts(self):
        saveMovement(self.connection, "2024-01-01", "Gasto", "Coffee", "1")
        saveMovement(self.connection, "2024-01-02", "Gasto", "Lunch", "2")
        with self.connection:
            self.connection.execute("INSERT INTO concepts (name) VALUES ('Food')")
        app = Application(self.root, self.connection)
        app.tabs.select(app.uniqueFrame)
        items = list(app.conceptsTable.get_children())
        app.conceptsTable.selection_set(items)
        with patch.object(app, "clipboardText", return_value="Food"):
            app.pasteConceptCategory()
        self.assertEqual(
            dict(self.connection.execute(
                "SELECT description, category FROM concept_categories")),
            {"Coffee": "Food", "Lunch": "Food"})
        self.assertEqual(str(app.conceptsTable.cget("selectmode")), "extended")

    def testConceptCategoryPopupOpensAndFilters(self):
        saveMovement(self.connection, "2024-01-01", "Gasto", "Coffee", "1")
        self.connection.execute("INSERT INTO concepts (name) VALUES ('Travel')")
        app = Application(self.root, self.connection)
        app.tabs.select(app.uniqueFrame)
        self.root.geometry("1200x800")
        self.root.deiconify()
        self.root.update()
        item = app.conceptItems["Coffee"]
        x, y, width, height = app.conceptsTable.bbox(item, "category")
        app.conceptsTable.event_generate("<Button-1>", x=x + width // 2, y=y + height // 2)
        self.root.update()
        editor = app.categoryEntry
        popup = editor.tk.call("ttk::combobox::PopdownWindow", editor)
        self.assertEqual(editor.tk.call("wm", "state", popup), "normal")
        editor.set("trav")
        app.filterCategoryChoices(Mock(widget=editor, keysym="v"))
        self.root.update()
        self.assertEqual(editor.tk.splitlist(editor.tk.call(f"{popup}.f.l", "get", 0, "end")), ("Travel",))
        editor.tk.call("event", "generate", f"{popup}.f.l", "<ButtonPress-1>", "-x", 5, "-y", 5)
        editor.tk.call("event", "generate", f"{popup}.f.l", "<ButtonRelease-1>", "-x", 5, "-y", 5)
        self.root.update()
        self.assertEqual(app.categories["Coffee"], "Travel")
        app.cancelCategoryEdit()
        self.root.update()
        self.assertEqual(editor.tk.call("wm", "state", popup), "withdrawn")

    def testMovementCategoryEditingAndConceptAutocomplete(self):
        for description in ("Coffee", "Coffee", "Coffee ID123"):
            saveMovement(self.connection, "2024-01-02", "Gasto", description, "1")
        with self.connection:
            self.connection.executemany("INSERT INTO concepts (name) VALUES (?)", [("Food",), ("Travel",)])
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        self.root.geometry("1200x800")
        self.root.deiconify()
        self.root.update()

        def categoryClick(table, item, time, double=False):
            table.xview_moveto(1)
            self.root.update()
            x, y, width, height = table.bbox(item, "category")
            self.assertEqual(table.column(table.identify_column(x + width // 2), "id"), "category")
            for offset in ((0, 100) if double else (0,)):
                table.event_generate("<ButtonPress-1>", x=x + width // 2, y=y + height // 2, time=time + offset)
                table.event_generate("<ButtonRelease-1>", x=x + width // 2, y=y + height // 2, time=time + offset + 10)
            self.root.update()

        table = app.table
        item = next(item for item in table.get_children() if table.set(item, "description") == "Coffee")
        categoryClick(table, item, 1000)
        table.focus_force()
        table.event_generate("<KeyPress>", keysym="f")
        self.root.update()
        editor = app.movementCategoryEditors[table]
        self.assertTrue(editor.winfo_ismapped(), (app.movementCategoryEdit, app.movementCategoryCell, self.root.tk.call("focus")))
        self.assertEqual(editor.get(), "Food")
        editor.focus_force()
        editor.event_generate("<KeyPress-Return>")
        self.root.update()
        self.assertEqual(app.categories["Coffee"], "Food")

        self.assertEqual(app.categories["Coffee ID123"], "")
        self.assertEqual(app.groupCategory("Coffee"), "Food")
        self.assertEqual(app.conceptsTable.set(app.conceptItems["Coffee"], "category"), "Food")

        app.openDuplicates()
        self.root.update()
        table = app.duplicatesTable
        categoryClick(table, table.get_children()[0], 3000, double=True)
        editor = app.movementCategoryEditors[table]
        self.assertTrue(editor.winfo_ismapped(), (app.movementCategoryEdit, app.movementCategoryCell, self.root.tk.call("focus")))
        popup = editor.tk.call("ttk::combobox::PopdownWindow", editor)
        self.assertEqual(editor.tk.call("wm", "state", popup), "normal")
        editor.set("trAV")
        app.filterCategoryChoices(Mock(widget=editor, keysym="V"))
        self.assertEqual(editor.get(), "Travel")

        self.assertEqual(editor.tk.splitlist(editor.tk.call(f"{popup}.f.l", "get", 0, "end")), ("Travel",))
        self.assertTrue(app.finishMovementCategoryEdit())
        self.assertEqual(editor.tk.call("wm", "state", popup), "withdrawn")
        self.assertEqual(app.categories["Coffee"], "Travel")
        self.assertTrue(all(app.table.set(item, "category") == "Travel" for item in app.table.get_children()
                            if app.table.set(item, "description") == "Coffee"))

        app.selectMonthlyMovements("2024-01", "Gasto", "Expenses")
        self.root.update()
        table = app.table
        item = next(item for item in table.get_children() if table.set(item, "description") == "Coffee")
        categoryClick(table, item, 5000, double=True)
        if app.movementCategoryEdit is None:
            app.openMovementCategory(table, item)
        editor = app.movementCategoryEditors[table]
        editor.set("ood")
        self.assertTrue(app.finishMovementCategoryEdit())
        self.assertEqual(app.categories["Coffee"], "Food")
        categoryClick(table, item, 7000, double=True)
        if app.movementCategoryEdit is None:
            app.openMovementCategory(table, item)
        editor.set("not a category")
        with patch("Expenses.messagebox.askyesno", return_value=False) as confirm:
            self.assertFalse(app.finishMovementCategoryEdit())
        confirm.assert_called_once()
        app.cancelMovementCategoryEdit()
        self.assertEqual(app.categories["Coffee"], "Food")
        categoryClick(table, item, 9000, double=True)
        if app.movementCategoryEdit is None:
            app.openMovementCategory(table, item)
        editor.set("Home")
        with patch("Expenses.messagebox.askyesno", return_value=True) as confirm:
            self.assertTrue(app.finishMovementCategoryEdit())
        confirm.assert_called_once()
        self.assertEqual(app.categories["Coffee"], "Home")
        self.assertIn(("Home",), self.connection.execute(
            "SELECT name FROM concepts WHERE name = 'Home'").fetchall())

        app.tabs.select(app.uniqueFrame)
        self.root.update()
        item = app.conceptItems["Coffee"]
        x, y, width, height = app.conceptsTable.bbox(item, "category")
        app.conceptsTable.event_generate("<Button-1>", x=x + width // 2, y=y + height // 2)
        self.root.update()
        app.categoryEntry.set("trav")
        app.filterCategoryChoices(Mock(widget=app.categoryEntry, keysym="v"))
        self.assertEqual(app.categoryEntry.get(), "Travel")
        self.assertTrue(app.finishCategoryEdit())
        self.assertEqual(app.categories["Coffee"], "Travel")
        self.assertEqual(app.categories["Coffee ID123"], "Travel")

    def testCorrectOverstatedIncomeDeletesExpenseAtomically(self):
        saveMovement(
            self.connection, "2026-12-01", "Ingreso", "Salary", "1000")
        saveMovement(
            self.connection, "2026-12-02", "Gasto",
            "Erroneous overpayment", "120")
        expenseId = self.connection.execute(
            "SELECT id FROM movements WHERE type = 'Gasto'").fetchone()[0]
        expense, incomes = incomeCorrectionCandidates(
            self.connection, expenseId)
        self.assertEqual(expense[4], 12000)
        self.assertEqual(incomes[0][3], "Salary")
        self.assertEqual(
            applyIncomeCorrection(
                self.connection, expenseId, incomes[0][0]),
            88000)
        rows = getMovements(self.connection)
        self.assertEqual(len(rows), 2)
        self.assertEqual(
            {row[2:5] for row in rows},
            {("Ingreso", "Salary", 88000),
             ("Gasto", "Erroneous overpayment", 0)})
        correction = self.connection.execute(
            "SELECT incomeMovementId, expenseCents "
            "FROM income_corrections").fetchone()
        self.assertEqual(correction, (incomes[0][0], 12000))
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        self.assertIn(
            f"Corrected with income #{incomes[0][0]}",
            app.table.set(str(expenseId), "description"))
        self.assertIn(
            f"Corrected by expense #{expenseId}",
            app.table.set(str(incomes[0][0]), "description"))
        undoIncomeCorrection(self.connection, expenseId)
        app.refresh()
        self.assertNotIn(
            "Corrected",
            app.table.set(str(expenseId), "description"))
        self.assertEqual(
            {row[2:5] for row in getMovements(self.connection)},
            {("Ingreso", "Salary", 100000),
             ("Gasto", "Erroneous overpayment", 12000)})

    def testOpenIncomeCorrectionFromMovementAction(self):
        saveMovement(
            self.connection, "2026-12-01", "Gasto", "Wrong expense", "5")
        app = Application(self.root, self.connection)
        with patch("Expenses.IncomeCorrectionView") as correction:
            app.correctOverstatedIncome(1)
        correction.assert_called_once_with(
            app.window, self.connection, 1, app.refresh)

    def testTasksBelongToProjectsAndTrackMovements(self):
        projectId = saveProject(self.connection, "House")
        taskId = saveProjectBudget(
            self.connection, projectId=projectId, stage="Floor",
            startDate="2026-12-05", days=10, budget="2000",
            status="Planned")
        saveMovement(
            self.connection, "2026-12-06", "Gasto",
            "Materials", "500")
        movementId = self.connection.execute(
            "SELECT id FROM movements").fetchone()[0]
        saveProjectBudgetMovements(
            self.connection, taskId, [movementId])
        rows = {
            row[0]: row for row in projectBudgetRows(self.connection)}
        self.assertIsNone(rows[taskId][1])
        self.assertEqual(rows[taskId][7], 50000)
        self.assertEqual(rows[taskId][9], 150000)
        deleteProjectBudget(self.connection, taskId)

    def testProjectBudgetsTabRendersHierarchy(self):
        projectId = saveProject(self.connection, "Floor", "2000")
        app = Application(self.root, self.connection)
        self.assertIn("Projects", [
            app.tabs.tab(tab, "text") for tab in app.tabs.tabs()])
        app.projectBudgets.refresh()
        self.assertTrue(
            app.projectBudgets.page.table.exists(str(projectId)))
        self.assertEqual(
            app.monthlyTabs.tab(app.projectChart, "text"), "Projects")

    def testProjectSummaryShowsRemainingBelowSpent(self):
        projectId = saveProject(self.connection, "Floor", "2000")
        saveProject(self.connection, "Kitchen", "500")
        app = Application(self.root, self.connection)
        app.projectBudgets.refresh()
        self.assertTrue(app.projectBudgets.table.exists(str(projectId)))
        self.assertIn(
            " | Spent: 0,00 € | Remaining: 0,00 € | New row",
            app.projectBudgets.summary.get())
        self.assertFalse(hasattr(app.projectChart, "summary"))

    def testApplicationOpensProjectTabsFromProjectsMenu(self):
        roofId = saveProject(self.connection, "Roof")
        saveProject(self.connection, "Kitchen")
        app = Application(self.root, self.connection)
        labels = [
            app.tabs.tab(tab, "text")
            for tab in app.tabs.tabs()]
        self.assertEqual(
            labels[labels.index("Projects"):],
            [
                "Projects", "Tickets", "Products", "Suppliers",
            ])
        event = Mock(x=10, y=10, x_root=20, y_root=20)
        with patch.object(
                app.projectBudgets.table, "identify_row",
                return_value=str(roofId)), patch(
                "showProjects.tk.Menu") as menuClass:
            app.projectBudgets.openMenu(event)
        menu = menuClass.return_value
        openCall = next(
            call for call in menu.add_command.call_args_list
            if call.kwargs["label"] == "Open project")
        openCall.kwargs["command"]()
        labels = [
            app.tabs.tab(tab, "text")
            for tab in app.tabs.tabs()]
        self.assertIn("Roof", labels)
        self.assertIn(roofId, app.projectChartTabs)
        self.assertIn(
            "Roof", [
                app.monthlyTabs.tab(tab, "text")
                for tab in app.monthlyTabs.tabs()])
        tabsByLabel = {
            app.tabs.tab(tab, "text"): tab for tab in app.tabs.tabs()}
        self.assertEqual(
            app.tabs.tab(tabsByLabel["Products"], "image"),
            str(app.catalogTabMarker))
        self.assertEqual(
            app.tabs.tab(tabsByLabel["Suppliers"], "image"),
            str(app.catalogTabMarker))
        self.assertEqual(
            app.tabs.tab(tabsByLabel["Roof"], "image"),
            str(app.projectTabMarker))
        with patch.object(
                app.tabs, "index",
                return_value=list(app.tabs.tabs()).index(
                    tabsByLabel["Roof"])), patch(
                "showProjects.tk.Menu") as tabMenuClass:
            app.openTabMenu(
                Mock(x=10, y=2, x_root=20, y_root=10))
        closeCall = next(
            call for call
            in tabMenuClass.return_value.add_command.call_args_list
            if call.kwargs["label"] == "Close project tab")
        closeCall.kwargs["command"]()
        app.refresh()
        self.assertNotIn(
            "Roof", [
                app.tabs.tab(tab, "text") for tab in app.tabs.tabs()])
        self.assertNotIn(
            "Roof", [
                app.monthlyTabs.tab(tab, "text")
                for tab in app.monthlyTabs.tabs()])
        self.assertEqual(
            self.connection.execute(
                "SELECT value FROM app_settings "
                "WHERE key = 'open_project_tabs'"
            ).fetchone(), ("",))

    def testApplicationRestoresOpenProjectTabs(self):
        projectId = saveProject(self.connection, "Roof")
        app = Application(self.root, self.connection)
        app.openProjectTask(projectId, activate=False)
        restored = Application(self.root, self.connection)
        self.assertIn(
            projectId, restored.projectTaskTabs)
        self.assertIn(
            "Roof", [
                restored.tabs.tab(tab, "text")
                for tab in restored.tabs.tabs()])
        self.assertIn(
            projectId, restored.projectChartTabs)

    def testProjectChartMenuClosesMatchingTableTab(self):
        projectId = saveProject(
            self.connection, "Roof")
        app = Application(self.root, self.connection)
        app.openProjectTask(projectId, activate=False)
        chart = app.projectChartTabs[projectId][0]
        with patch.object(
                app.monthlyTabs, "index",
                return_value=list(
                    app.monthlyTabs.tabs()).index(str(chart))), patch(
                "showProjects.tk.Menu") as menuClass:
            app.openChartTabMenu(
                Mock(x=10, y=2, x_root=20, y_root=10))
        closeCall = next(
            call for call in
            menuClass.return_value.add_command.call_args_list
            if call.kwargs["label"] == "Close project tabs")
        closeCall.kwargs["command"]()
        self.assertNotIn(projectId, app.projectTaskTabs)
        self.assertNotIn(projectId, app.projectChartTabs)

    def testProjectBudgetStepUsesItemWastedAmount(self):
        roofId = saveProject(
            self.connection, "Roof", "10000",
            "In progress")
        stepId = saveBudgetStep(
            self.connection, roofId, "Tiles",
            "2026-12-01", 10, "3000", "Planned")
        enableProjectBudget(self.connection, roofId)
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Roof materials", "50")
        saveMovementItems(self.connection, 1, [
            Item("Tiles", "units", 1000, "5", roofId, stepId)])
        project = projectRows(self.connection)[0]
        self.assertEqual(project[5], 5000)
        step = projectStepRows(
            self.connection, roofId)[0]
        self.assertEqual(step[6], 5000)
        self.assertEqual(step[7], 295000)
        options = assignmentOptions(self.connection)
        self.assertEqual(
            options["Roof / Tiles"], (roofId, stepId))

    def testProjectBudgetWindowAddsStepDays(self):
        projectId = saveProject(self.connection, "Roof")
        window = tk.Toplevel(self.root)
        view = ProjectBudgetView(
            window, self.connection, projectId, lambda: None)
        self.assertEqual(
            str(view.table.cget("selectmode")), "extended")
        self.assertFalse(any(
            view.table.item("__new", "values")))
        self.assertEqual(
            view.table["columns"],
            ("step", "budget", "days", "wasted", "remaining",
             "spentPercent", "budgetPercent",
             "progress", "lines"))
        event = Mock(x=10, y=10)
        with patch.object(
                view.table, "identify_region",
                return_value="cell"), patch.object(
                view.table, "identify_row",
                return_value="__new"), patch.object(
                view.table, "identify_column",
                return_value="#2"), patch.object(
                view.table, "column",
                return_value="budget"), patch.object(
                view, "startEdit") as edit:
            view.editAt(event)
        edit.assert_called_once_with("__new", "budget")
        view.table.set("__new", "step", "Tiles")
        view.table.set("__new", "days", "12")
        view.table.set("__new", "budget", "3000")
        view.editor = ttk.Entry(view.table)
        view.editor.insert(0, "Tiles")
        view.editorItem = "__new"
        view.editorColumn = "step"
        self.assertTrue(view.finishEdit())
        self.assertEqual(
            projectStepRows(self.connection, projectId)[0][3], 12)
        window.destroy()

    def testProjectTasksKeepSequentialDragOrder(self):
        projectId = saveProject(self.connection, "Roof")
        first = saveBudgetStep(
            self.connection, projectId, "Zulu",
            "2026-12-01", 1, "10", "Planned")
        second = saveBudgetStep(
            self.connection, projectId, "Alpha",
            "2026-12-02", 1, "10", "Planned")
        self.assertEqual(
            [row[1] for row in projectStepRows(
                self.connection, projectId)],
            ["Zulu", "Alpha"])
        view = ProjectBudgetView(
            self.root, self.connection, projectId, lambda: None)
        with patch.object(
                view.table, "identify_row",
                return_value=str(second)):
            view.startTaskDrag(Mock(y=10))
        with patch.object(
                view.table, "identify_row",
                return_value=str(first)):
            view.dragTask(Mock(y=30))
        view.finishTaskDrag()
        self.assertEqual(
            [row[1] for row in projectStepRows(
                self.connection, projectId)],
            ["Alpha", "Zulu"])
        saveTaskOrder(
            self.connection, projectId, [first, second])
        self.assertEqual(
            [row[1] for row in projectStepRows(
                self.connection, projectId)],
            ["Zulu", "Alpha"])

    def testProjectDetailChartShowsProjectAndTaskMetrics(self):
        projectId = saveProject(
            self.connection, "Roof", "1000", "In progress")
        firstTask = saveBudgetStep(
            self.connection, projectId, "Tiles",
            "2026-12-01", 10, "500", "In progress",
            progress=60)
        saveBudgetStep(
            self.connection, projectId, "Frame",
            "2026-12-02", 5, "250", "Planned", progress=0)
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Materials", "30")
        saveMovementItems(
            self.connection, 1, [
                Item(
                    "Tiles", "m2", 3000, "1",
                    projectId, firstTask)])
        app = Application(self.root, self.connection)
        app.openProjectTask(projectId)
        view = app.projectTaskTabs[projectId][1]
        chart = app.projectChartTabs[projectId][0]
        self.assertEqual(
            chart.projectMetrics,
            (100000, 3000, 75000, 40))
        taskMetrics = {
            name: (budget, spent, progress)
            for name, budget, spent, progress
            in chart.taskRows}
        self.assertEqual(
            taskMetrics["Tiles"], (50000, 3000, 60))
        self.assertEqual(
            taskMetrics["Frame"], (25000, 0, 0))
        chart.draw()
        self.assertGreater(
            len(chart.canvas.find_all()), 10)
        self.assertGreaterEqual(
            float(chart.canvas.cget(
                "scrollregion").split()[2]),
            250 + len(chart.taskRows) * 110 + 28)
        self.assertEqual(
            app.monthlyTabs.tab(chart, "text"),
            "Roof")
        self.assertEqual(
            app.monthlyTabs.select(), str(chart))
        self.assertTrue(view.table.exists(str(firstTask)))
        app.tabs.select(app.projectsFrame)
        app.changeTab()
        self.assertEqual(
            app.monthlyTabs.select(), str(app.projectChart))
        app.tabs.select(app.projectTaskTabs[projectId][0])
        app.changeTab()
        self.assertEqual(
            app.monthlyTabs.select(), str(chart))
        app.monthlyTabs.select(app.projectChart)
        app.changeChartTab(None)
        self.assertEqual(
            app.tabs.select(), str(app.projectsFrame))
        app.monthlyTabs.select(chart)
        app.changeChartTab(None)
        self.assertEqual(
            app.tabs.select(),
            str(app.projectTaskTabs[projectId][0]))

    def testProjectTaskShowsBudgetPercentAndUpdatesExceededTotal(self):
        projectId = saveProject(
            self.connection, "Roof", "1000")
        taskId = saveBudgetStep(
            self.connection, projectId, "Tiles",
            "2026-12-01", 5, "400", "Planned")
        window = tk.Toplevel(self.root)
        view = ProjectBudgetView(
            window, self.connection, projectId, lambda: None)
        self.assertIn(
            f"Project budget: {formatAmount(100000)}",
            view.summary.get())
        self.assertEqual(
            view.table.set(str(taskId), "budgetPercent"), "40.0%")
        self.assertTrue(
            view.table.heading(
                "budgetPercent", "text").startswith("% Budget"))
        view.drawProgressCells()
        self.assertTrue(view.progressCells)
        self.assertEqual(
            len(view.progressCells), 3)
        budgetCell = view.progressCells[0]
        budgetFill = next(
            shape for shape in budgetCell.find_all()
            if budgetCell.type(shape) == "rectangle"
            and budgetCell.itemcget(shape, "fill") == "#45a85a")
        self.assertAlmostEqual(
            budgetCell.coords(budgetFill)[2],
            2 + (float(budgetCell.cget("width")) - 4) * 0.4)
        view.startEdit(str(taskId), "budget")
        view.editor.delete(0, "end")
        view.editor.insert(0, "1100")
        with patch.object(
                view, "askProjectBudgetAction") as budgetPrompt:
            self.assertTrue(view.finishEdit())
        budgetPrompt.assert_not_called()
        self.assertEqual(
            self.connection.execute(
                "SELECT estimatedCents FROM projects WHERE id = ?",
                (projectId,)).fetchone(), (100000,))
        self.assertEqual(
            view.table.set(str(taskId), "budgetPercent"), "110.0%")
        with self.connection:
            self.connection.execute(
                "UPDATE projects SET estimatedCents = ? WHERE id = ?",
                (100000, projectId))
        with patch.object(
                view, "askProjectBudgetAction",
                return_value=("adjust", "")):
            view.offerProjectBudgetUpdate(taskId)
        self.assertEqual(
            self.connection.execute(
                "SELECT budgetCents FROM project_budgets WHERE id = ?",
                (taskId,)).fetchone(), (100000,))
        with self.connection:
            self.connection.execute(
                "UPDATE project_budgets SET budgetCents = ? WHERE id = ?",
                (110000, taskId))
        with patch.object(
                view, "askProjectBudgetAction",
                return_value=("accept", "1150")):
            view.offerProjectBudgetUpdate(taskId)
        self.assertEqual(
            self.connection.execute(
                "SELECT budgetCents FROM project_budgets WHERE id = ?",
                (taskId,)).fetchone(), (115000,))
        view.refresh()
        self.assertEqual(
            view.table.set(str(taskId), "budgetPercent"), "115.0%")
        view.drawProgressCells()
        cell = view.progressCells[0]
        self.assertIn(
            "115.0%",
            [cell.itemcget(shape, "text")
             for shape in cell.find_all()
             if cell.type(shape) == "text"])
        fill = next(
            shape for shape in cell.find_all()
            if cell.type(shape) == "rectangle"
            and cell.itemcget(shape, "fill") == "#d92d20")
        self.assertAlmostEqual(
            cell.coords(fill)[2], float(cell.cget("width")) - 2)
        self.assertAlmostEqual(
            cell.coords(fill)[1], 3)
        self.assertIn(
            "#b42318",
            [cell.itemcget(shape, "fill")
             for shape in cell.find_all()
             if cell.type(shape) == "text"])
        window.destroy()

    def testProjectProgressIsBudgetWeightedFromTasks(self):
        projectId = saveProject(
            self.connection, "Roof", "1000",
            "In progress", progress=90)
        firstTask = saveBudgetStep(
            self.connection, projectId, "Tiles",
            "2026-12-01", 1, "700", "In progress",
            progress=25)
        saveBudgetStep(
            self.connection, projectId, "Frame",
            "2026-12-02", 1, "300", "In progress",
            progress=100)
        self.assertEqual(
            projectRows(self.connection)[0][4], 48)
        view = ProjectBudgetView(
            self.root, self.connection, projectId, lambda: None)
        view.startEdit(str(firstTask), "progress")
        view.editor.delete(0, "end")
        view.editor.insert(0, "50")
        self.assertTrue(view.finishEdit())
        self.assertEqual(
            projectStepRows(
                self.connection, projectId)[0][9], 50)
        saveBudgetStep(
            self.connection, projectId, "Tiles",
            "2026-12-01", 1, "700", "In progress",
            identifier=firstTask)
        self.assertEqual(
            projectStepRows(
                self.connection, projectId)[0][9], 50)
        self.assertEqual(
            projectRows(self.connection)[0][4], 65)

    def testProjectSpentCanExceedBudgetAndShowsOverage(self):
        projectId = saveProject(
            self.connection, "Roof", "100", "In progress")
        taskId = saveBudgetStep(
            self.connection, projectId, "Tiles",
            "2026-12-01", 1, "50", "In progress")
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Extra materials", "120")
        saveMovementItems(self.connection, 1, [
            Item(
                "Tiles", "units", 12000, "1",
                projectId, taskId)])
        projects = ProjectsView(
            self.root, self.connection, lambda: None,
            lambda *args: None)
        self.assertEqual(
            projects.table.set(str(projectId), "spentPercent"),
            "120.0%")
        self.assertIn(
            "over", projects.table.item(
                str(projectId), "tags"))
        tasks = ProjectBudgetView(
            self.root, self.connection, projectId, lambda: None)
        self.assertEqual(
            tasks.table.set(str(taskId), "spentPercent"),
            "240.0%")
        self.assertIn(
            "over", tasks.table.item(str(taskId), "tags"))

    def testIncreaseTaskBudgetClosesDialogOnFirstClick(self):
        projectId = saveProject(
            self.connection, "Roof", "1000")
        taskId = saveBudgetStep(
            self.connection, projectId, "Tiles",
            "2026-12-01", 5, "400", "Planned")
        window = tk.Toplevel(self.root)
        view = ProjectBudgetView(
            window, self.connection, projectId, lambda: None)
        view.editor = ttk.Entry(view.table)
        view.editor.insert(0, "1100")
        view.editorItem = str(taskId)
        view.editorColumn = "budget"

        def chooseIncrease():
            dialog = next(
                child for child in view.winfo_children()
                if isinstance(child, tk.Toplevel)
                and child.title() == "Project budget exceeded")
            def findButton(widget):
                for child in widget.winfo_children():
                    if (isinstance(child, ttk.Button)
                            and child.cget("text")
                            == "Increase budget"):
                        return child
                    button = findButton(child)
                    if button is not None: return button
                return None
            findButton(dialog).invoke()

        self.root.after(30, chooseIncrease)
        self.assertTrue(view.finishEdit())
        self.assertFalse(view.finishingEdit)
        self.assertFalse(any(
            isinstance(child, tk.Toplevel)
            and child.title() == "Project budget exceeded"
            for child in view.winfo_children()))
        self.assertEqual(
            self.connection.execute(
                "SELECT estimatedCents FROM projects WHERE id = ?",
                (projectId,)).fetchone(), (110000,))
        window.destroy()

    def testProjectDoubleEditsAndTripleOpensProject(self):
        projectId = saveProject(self.connection, "Roof")
        app = Application(self.root, self.connection)
        projects = app.projectBudgets
        self.assertEqual(str(projects.table.cget("selectmode")), "extended")
        self.assertNotIn(projectId, getattr(app, "projectTaskTabs", {}))
        event = Mock(x=10, y=10)
        with patch.object(
                projects.table, "identify_region",
                return_value="cell"), patch.object(
                projects.table, "identify_row",
                return_value=str(projectId)), patch.object(
                projects.table, "identify_column",
                return_value="#1"), patch.object(
                projects.table, "column",
                return_value="project"), patch.object(
                projects, "startEdit") as edit:
            projects.editCell(event)
        edit.assert_called_once_with(str(projectId), "project")
        with patch.object(
                projects.table, "identify_row",
                return_value=str(projectId)):
            projects.openProject(event)
        frame, view = app.projectTaskTabs[projectId]
        self.assertEqual(app.tabs.tab(frame, "text"), "Roof")
        self.assertEqual(app.tabs.select(), str(frame))
        view.table.set("__new", "step", "Install tiles")
        view.table.set("__new", "days", "5")
        view.table.set("__new", "budget", "300")
        view.editor = ttk.Entry(view.table)
        view.editor.insert(0, "Install tiles")
        view.editorItem = "__new"
        view.editorColumn = "step"
        self.assertTrue(view.finishEdit())
        tasks = taskRows(self.connection, projectId)
        self.assertEqual(tasks[0].name, "Install tiles")
        self.assertEqual(tasks[0].budgetCents, 30000)
        self.assertTrue(view.table.exists(str(tasks[0].identifier)))
        app.closeProjectTask(projectId)
        self.assertNotIn(projectId, app.projectTaskTabs)
        self.assertNotIn(str(frame), app.tabs.tabs())

    def testCatalogTablesKeepOrderUntilTabReentry(self):
        first = saveProduct(
            self.connection, "Alpha product", "units", "1",
            "Alpha supplier")
        saveProduct(
            self.connection, "Beta product", "units", "2",
            "Beta supplier")
        app = Application(self.root, self.connection)
        app.tabs.select(app.productsFrame)
        self.root.update()
        products = app.productsView
        self.assertEqual(
            [products.table.set(item, "concept")
             for item in products.table.get_children()
             if item != "__new"],
            ["Alpha product", "Beta product"])
        products.editor = ttk.Entry(products.table)
        products.editor.insert(0, "Zulu product")
        products.editorItem = str(first)
        products.editorColumn = "concept"
        self.assertTrue(products.finishEdit())
        self.root.update()
        self.assertEqual(
            [products.table.set(item, "concept")
             for item in products.table.get_children()
             if item != "__new"],
            ["Zulu product", "Beta product"])
        app.tabs.select(app.listFrame)
        self.root.update()
        app.tabs.select(app.productsFrame)
        self.root.update()
        self.assertEqual(
            [products.table.set(item, "concept")
             for item in products.table.get_children()
             if item != "__new"],
            ["Beta product", "Zulu product"])

        app.tabs.select(app.suppliersFrame)
        self.root.update()
        suppliers = app.suppliersView
        supplierId = next(
            row[0] for row in supplierRows(self.connection)
            if row[1] == "Alpha supplier")
        suppliers.editor = ttk.Entry(suppliers.table)
        suppliers.editor.insert(0, "Zulu supplier")
        suppliers.editorItem = str(supplierId)
        suppliers.editorColumn = "supplier"
        self.assertTrue(suppliers.finishEdit())
        self.root.update()
        self.assertEqual(
            [suppliers.table.set(item, "supplier")
             for item in suppliers.table.get_children()
             if item != "__new"][:2],
            ["Zulu supplier", "Beta supplier"])
        app.tabs.select(app.listFrame)
        self.root.update()
        app.tabs.select(app.suppliersFrame)
        self.root.update()
        self.assertEqual(
            [suppliers.table.set(item, "supplier")
             for item in suppliers.table.get_children()
             if item != "__new"][:2],
            ["Beta supplier", "Zulu supplier"])

    def testProjectTaskAndProductTablesDeleteMultipleSelectedRows(self):
        first = saveProject(self.connection, "Roof")
        second = saveProject(self.connection, "Kitchen")
        saveBudgetStep(
            self.connection, first, "First task",
            "2026-12-01", 1, "10", "Planned")
        saveBudgetStep(
            self.connection, first, "Second task",
            "2026-12-02", 1, "20", "Planned")
        saveProduct(self.connection, "Tile", "m2", "10")
        saveProduct(self.connection, "Screw", "units", "1")
        app = Application(self.root, self.connection)
        projects = app.projectBudgets
        products = app.productsView
        app.openProjectTask(first, activate=False)
        taskView = app.projectTaskTabs[first][1]
        self.assertEqual(
            str(taskView.table.cget("selectmode")), "extended")
        self.assertEqual(
            str(products.table.cget("selectmode")), "extended")
        with patch(
                "showProjects.messagebox.askyesno",
                return_value=True), patch(
                "showProducts.messagebox.askyesno",
                return_value=True):
            taskView.table.selection_set(
                *taskView.table.get_children()[:-1])
            taskView.deleteSelected()
            products.table.selection_set(
                *products.table.get_children()[:-1])
            products.deleteSelected()
            projects.table.selection_set(
                str(first), str(second))
            projects.deleteSelected()
        self.assertFalse(projectRows(self.connection))
        self.assertFalse(
            self.connection.execute(
                "SELECT id FROM project_budgets").fetchall())
        self.assertFalse(productRows(self.connection))

    def testUsedProductsShowTicketUsageBeforeDelete(self):
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Hardware store", "25")
        first = saveProduct(
            self.connection, "Hinges", "units", "2,50",
            "Hardware")
        second = saveProduct(
            self.connection, "Screws", "boxes", "5",
            "Hardware")
        saveMovementItems(self.connection, 1, [
            Item(
                "Hinges", "units", 250, "2",
                productId=first),
            Item(
                "Screws", "boxes", 500, "1",
                productId=second)])
        app = Application(self.root, self.connection)
        products = app.productsView
        products.table.selection_set(str(first), str(second))
        with patch.object(
                products, "confirmProductDeletion",
                return_value=False) as confirm:
            products.deleteSelected()
        self.assertEqual(len(productRows(self.connection)), 2)
        selectedProducts, usages = confirm.call_args.args
        self.assertEqual(
            {product.name for product in selectedProducts},
            {"Hinges", "Screws"})
        self.assertEqual(len(usages), 2)
        self.assertEqual(
            {name for name, _ in usages},
            {"Hinges", "Screws"})
        with patch.object(
                products, "confirmProductDeletion",
                return_value=True):
            products.deleteSelected()
        self.assertFalse(productRows(self.connection))
        self.assertEqual(
            [item.concept for item in loadMovementItems(
                self.connection, 1)],
            ["Unknown", "Unknown"])

    def testProjectChartUsesDeclaredProgressAgainstBudget(self):
        roofId = saveProject(
            self.connection, "Roof", "1000", "In progress")
        saveBudgetStep(
            self.connection, roofId, "Roof 1",
            "2026-12-01", 1, "750", "In progress", progress=40)
        saveBudgetStep(
            self.connection, roofId, "Roof 2",
            "2026-12-02", 1, "250", "In progress", progress=80)
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Roof materials", "250")
        saveMovementItems(self.connection, 1, [
            Item("Tiles", "units", 25000, "1", roofId)])
        openProject = Mock()
        view = ProjectChartView(
            self.root, self.connection, lambda: None, openProject)
        self.assertEqual(
            view.rows[0][1:5], (100000, 25000, 50000, 50))
        with patch.object(
                view.canvas, "winfo_width", return_value=800), patch.object(
                view.canvas, "winfo_height", return_value=600):
            view.draw()
        self.assertTrue(view.canvas.find_withtag("budgetPieSlice"))
        self.assertTrue(view.canvas.find_withtag("spentPieSlice"))
        self.assertTrue(view.canvas.find_withtag("progressPieSlice"))
        self.assertGreaterEqual(
            float(view.canvas.cget(
                "scrollregion").split()[2]),
            len(view.rows) * 140)
        self.assertEqual(
            view.overviewMetrics[:3],
            (100000, 25000, 100000))
        self.assertAlmostEqual(
            view.overviewMetrics[3], 50.0)
        self.assertFalse(hasattr(view, "summary"))
        finishedId = saveProject(
            self.connection, "Finished", "500", "Done")
        saveBudgetStep(
            self.connection, finishedId, "Finished task",
            "2026-12-01", 1, "500", "Done", progress=100)
        self.assertFalse(view.showFinished.get())
        view.refresh()
        self.assertEqual(
            [row[0] for row in view.rows], ["Roof"])
        view.showFinished.set(True)
        view.refresh()
        self.assertEqual(
            {row[0] for row in view.rows}, {"Finished", "Roof"})
        self.assertAlmostEqual(
            view.overviewMetrics[3], 66.666666, places=5)
        view.openProject(roofId)
        openProject.assert_called_once_with(roofId)

    def testProjectChartAlignsOverviewAndTogglesStackedBars(self):
        projectId = saveProject(self.connection, "Roof", "100")
        view = ProjectChartView(self.root, self.connection, lambda: None)
        view.rows = [("Roof", 10000, 2500, 5000, 50, "Planned", projectId)]
        view.overviewMetrics = (10000, 2500, 10000, 50)
        self.assertTrue(view.stacked.get())
        self.assertTrue(view.proportional.get())
        proportionalControls = [
            child for child in view.chartControls.winfo_children()
            if (isinstance(child, ttk.Checkbutton)
                and child.cget("text") == "Proportional")]
        self.assertEqual(len(proportionalControls), 1)
        view.proportional.set(False)
        view.proportional.set(True)
        view.stacked.set(False)
        with patch.object(view.canvas, "winfo_width", return_value=800), patch.object(
                view.canvas, "winfo_height", return_value=300):
            view.draw()
            projectItems = view.canvas.find_withtag(f"project{projectId}")
            bars = [item for item in projectItems if view.canvas.type(item) == "rectangle"]
            self.assertEqual(len(bars), 3)
            self.assertGreater(min(view.canvas.coords(item)[0] for item in bars), 288)
            self.assertFalse(view.canvas.find_withtag("stackedBudget"))
            view.stacked.set(True)
            view.draw()
            budget = view.canvas.coords(view.canvas.find_withtag("stackedBudget")[0])
            spent = view.canvas.coords(view.canvas.find_withtag("stackedSpent")[0])
            progress = view.canvas.coords(view.canvas.find_withtag("stackedProgress")[0])
            self.assertEqual((budget[0], budget[2]), (spent[0], spent[2]))
            self.assertAlmostEqual(spent[1], budget[3] - (budget[3] - budget[1]) * 0.25)
            self.assertAlmostEqual(progress[1], (budget[1] + budget[3]) / 2)
            self.assertIn(f"project{projectId}", view.canvas.gettags(view.canvas.find_withtag("stackedProgress")[0]))
            view.stacked.set(False)
            view.draw()
            self.assertFalse(view.canvas.find_withtag("stackedBudget"))

    def testProjectChartsUseSameVerticalLayout(self):
        projectId = saveProject(self.connection, "Roof", "100")
        overview = ProjectChartView(self.root, self.connection, lambda: None)
        detail = ProjectDetailChartView(self.root, self.connection, projectId)
        overview.rows = [("Roof", 10000, 0, 0, 0, "Planned", projectId)]
        detail.projectMetrics = (10000, 0, 10000, 0)
        detail.materialRows = [("Tiles", 10000, 0, 0, None)]
        overview.stacked.set(False)
        detail.stacked.set(False)
        with patch.object(overview.canvas, "winfo_width", return_value=800), patch.object(
                overview.canvas, "winfo_height", return_value=300), patch.object(
                detail.canvas, "winfo_width", return_value=800), patch.object(
                detail.canvas, "winfo_height", return_value=300):
            overview.draw()
            detail.draw()
            def coordinates(canvas, tag):
                return [canvas.coords(item) for item in canvas.find_withtag(tag)]
            self.assertEqual(len(coordinates(overview.canvas, "overviewBar")), 3)
            overviewBars = coordinates(overview.canvas, "overviewBar")
            detailBars = coordinates(detail.canvas, "overviewBar")
            self.assertEqual(overviewBars[0], detailBars[0])
            self.assertEqual(overviewBars, detailBars)
            projectBars = [
                overview.canvas.coords(item)
                for item in overview.canvas.find_withtag(
                    f"project{projectId}")
                if overview.canvas.type(item) == "rectangle"]
            materialBars = [
                detail.canvas.coords(detail.canvas.find_withtag(tag)[0])
                for tag in (
                    "materialBudget", "materialSpent", "materialProgress")]
            self.assertEqual(len(projectBars), 3)
            self.assertEqual(projectBars[0][1], materialBars[0][1])
            for bars in (projectBars, materialBars):
                self.assertLessEqual(bars[0][3], 300)
                self.assertEqual(bars[1][1], bars[0][3])
                self.assertEqual(bars[2][1], bars[0][3])

    def testProjectChartsUseAvailableHeight(self):
        projectId = saveProject(self.connection, "Roof")
        overview = ProjectChartView(self.root, self.connection, lambda: None)
        detail = ProjectDetailChartView(self.root, self.connection, projectId)
        overview.rows = [("Roof", 10000, 2500, 5000, 50, "Open", projectId)]
        detail.projectMetrics = (10000, 2500, 10000, 50)
        detail.materialRows = [("Tiles", 10000, 2500, 50, None)]
        for stacked in (False, True):
            overview.stacked.set(stacked)
            detail.stacked.set(stacked)
            for height in (140, 220, 400):
                with self.subTest(stacked=stacked, height=height):
                    bars = []
                    for chart, tag in (
                            (overview, "stackedBudget" if stacked else f"project{projectId}Budget"),
                            (detail, "stackedBudget" if stacked else "materialBudget")):
                        with patch.object(chart.canvas, "winfo_width", return_value=800), patch.object(
                                chart.canvas, "winfo_height", return_value=height):
                            chart.draw()
                        coordinates = chart.canvas.coords(chart.canvas.find_withtag(tag)[0])
                        self.assertGreaterEqual(coordinates[3], height - 65)
                        self.assertLessEqual(coordinates[3], height - 40)
                        self.assertGreater(coordinates[3] - coordinates[1], height - 100)
                        bars.append(coordinates)
                    self.assertAlmostEqual(bars[0][1], bars[1][1])

    def testDefaultPaneSpaceFavorsTablesAndSashRemainsAdjustable(self):
        projectId = saveProject(self.connection, "Roof")
        saveMaterial(self.connection, projectId, "Tiles", budget="100")
        app = Application(self.root, self.connection)
        self.root.geometry("1200x760")
        self.root.deiconify()
        app.tabs.select(app.projectsFrame)
        self.root.update()
        self.assertGreater(app.movementArea.winfo_height(), app.monthlyTabs.winfo_height())
        originalHeight = app.monthlyTabs.winfo_height()
        originalBar = app.projectChart.canvas.coords(
            app.projectChart.canvas.find_withtag("stackedBudget")[0])
        x, y = app.panes.sash_coord(0)
        app.panes.sash_place(0, x, y + 40)
        self.root.update()
        self.assertGreater(app.monthlyTabs.winfo_height(), originalHeight)
        resizedBar = app.projectChart.canvas.coords(
            app.projectChart.canvas.find_withtag("stackedBudget")[0])
        self.assertGreater(resizedBar[3] - resizedBar[1], originalBar[3] - originalBar[1])
        self.assertGreater(resizedBar[3], originalBar[3])

    def testProjectChartsKeepLongLabelsScrollable(self):
        projectId = saveProject(self.connection, "Roof")
        overview = ProjectChartView(self.root, self.connection, lambda: None)
        detail = ProjectDetailChartView(self.root, self.connection, projectId)
        name = "Long name " * 80
        overview.rows = [(name, 0, 0, 0, 0, "Open", projectId)]
        detail.projectMetrics = (1, 0, 0, 0)
        detail.materialRows = [(name, 0, 0, 0, None)]
        for chart, tag in ((overview, f"project{projectId}"), (detail, "material")):
            with patch.object(chart.canvas, "winfo_width", return_value=800), patch.object(
                    chart.canvas, "winfo_height", return_value=140):
                chart.draw()
            labelBottom = chart.canvas.bbox(tag)[3]
            regionBottom = float(chart.canvas.cget("scrollregion").split()[3])
            self.assertLessEqual(labelBottom, 140)
            self.assertEqual(regionBottom, 140)
            self.assertEqual(float(chart.canvas.cget("scrollregion").split()[2]), 800)
            self.assertFalse(chart.canvas.cget("yscrollcommand"))
            nameItem = chart.canvas.find_withtag("compactName")[0]
            self.assertIn("…", chart.canvas.itemcget(nameItem, "text"))
            self.assertTrue(chart.canvas.tag_bind(nameItem, "<Enter>"))

    def testProjectPieLegendsFitBesideBars(self):
        projectId = saveProject(self.connection, "Roof")
        overview = ProjectChartView(self.root, self.connection, lambda: None)
        detail = ProjectDetailChartView(self.root, self.connection, projectId)
        names = [f"Long project or material name {index}" for index in range(12)]
        overview.rows = [(name, 100, 50, 100, 50, "Open", index + 1)
                         for index, name in enumerate(names)]
        detail.projectMetrics = (1200, 600, 1200, 50)
        detail.materialRows = [(name, 100, 50, 50, None) for name in names]
        for chart, barTag in ((overview, "project1"), (detail, "material")):
            for stacked in (False, True):
                chart.stacked.set(stacked)
                with patch.object(chart.canvas, "winfo_width", return_value=800), patch.object(
                        chart.canvas, "winfo_height", return_value=220):
                    chart.draw()
                legend = chart.canvas.find_withtag("budgetPieLegend")
                self.assertEqual(len(legend), len(names))
                self.assertTrue(all(chart.canvas.bbox(item)[3] <= 220 for item in legend))
                self.assertLess(chart.canvas.bbox("budgetPie")[2], chart.canvas.bbox(barTag)[0])
                self.assertEqual(float(chart.canvas.cget("scrollregion").split()[3]), 220)
                self.assertFalse(chart.canvas.cget("yscrollcommand"))
                if chart is overview:
                    pieTops = [
                        chart.canvas.bbox(tag)[1]
                        for tag in ("budgetPie", "spentPie", "progressPie")]
                    self.assertEqual(len(set(pieTops)), 1)
            chart.destroy()

    def testProjectChartsShareStackedStateWhenTabsOpenAndClose(self):
        first = saveProject(self.connection, "Roof", "100")
        second = saveProject(self.connection, "Kitchen", "200")
        self.connection.execute(
            "UPDATE projects SET estimatedCents = 10000 WHERE id IN (?, ?)",
            (first, second))
        app = Application(self.root, self.connection)
        app.openProjectMaterial(first, activate=False)
        app.openProjectMaterial(second, activate=False)
        overview = app.projectChart
        firstChart = app.projectChartTabs[first][0]
        secondChart = app.projectChartTabs[second][0]
        self.assertFalse(overview.compactX.get())
        firstChart.compactOption.invoke()
        self.assertTrue(overview.compactX.get())
        self.assertTrue(secondChart.compactX.get())
        overview.refresh()
        firstChart.materialRows = [("Tiles", 10000, 2500, 25, None)]
        secondChart.materialRows = [("Paint", 10000, 5000, 50, None)]
        self.assertTrue(overview.stacked.get())
        self.assertTrue(firstChart.stacked.get())
        self.assertTrue(secondChart.stacked.get())
        overview.stackedControl.invoke()
        self.assertFalse(firstChart.stacked.get())
        self.assertFalse(secondChart.stacked.get())
        firstChart.stackedControl.invoke()
        self.assertTrue(overview.stacked.get())
        self.assertTrue(secondChart.stacked.get())
        self.assertTrue(overview.canvas.find_withtag("stackedBudget"))
        self.assertTrue(secondChart.canvas.find_withtag("stackedBudget"))
        overview.stackedControl.invoke()
        self.assertFalse(firstChart.stacked.get())
        self.assertFalse(secondChart.canvas.find_withtag("stackedBudget"))
        self.assertEqual(len(overview.stacked.trace_info()), 4)
        app.closeProjectMaterial(first)
        self.assertEqual(len(overview.stacked.trace_info()), 3)
        secondChart.stackedControl.invoke()
        app.openProjectMaterial(first, activate=False)
        self.assertTrue(app.projectChartTabs[first][0].stacked.get())
        self.assertTrue(app.projectChartTabs[first][0].compactX.get())
        self.assertTrue(overview.canvas.find_withtag("stackedBudget"))

    def testProjectChartsShareGroupingControls(self):
        first = saveProject(self.connection, "Roof")
        second = saveProject(self.connection, "Kitchen")
        app = Application(self.root, self.connection)
        app.openProjectMaterial(first, activate=False)
        app.openProjectMaterial(second, activate=False)
        overview = app.projectChart
        firstChart = app.projectChartTabs[first][0]
        secondChart = app.projectChartTabs[second][0]
        self.assertTrue(all(chart.groupSmall.get() for chart in (overview, firstChart, secondChart)))
        firstChart.groupSmallOption.invoke()
        self.assertFalse(overview.groupSmall.get())
        self.assertFalse(secondChart.groupSmall.get())
        secondChart.smallPercentageText.set("4,5")
        secondChart.applySmallPercentage()
        self.assertEqual(overview.smallPercentageText.get(), "4.5")
        self.assertEqual(firstChart.smallPercentageText.get(), "4.5")
        self.assertEqual(len(overview.groupPercentage.trace_info()), 4)
        app.closeProjectMaterial(first)
        self.assertEqual(len(overview.groupPercentage.trace_info()), 3)
        app.openProjectMaterial(first, activate=False)
        reopened = app.projectChartTabs[first][0]
        self.assertFalse(reopened.groupSmall.get())
        self.assertEqual(reopened.smallPercentageText.get(), "4.5")

    def testProjectGroupingControlsFitSmallWindow(self):
        projectId = saveProject(self.connection, "Roof")
        app = Application(self.root, self.connection)
        app.openProjectMaterial(projectId, activate=False)
        self.root.geometry("720x440")
        self.root.deiconify()
        for chart in (app.projectChart, app.projectChartTabs[projectId][0]):
            app.monthlyTabs.select(chart)
            self.root.update()
            for control in (chart.groupSmallOption, chart.percentageEntry):
                self.assertTrue(control.winfo_ismapped())
                self.assertLessEqual(control.winfo_x() + control.winfo_width(), control.master.winfo_width())

    def testChartControlsFollowSelectedTabAfterSuppliers(self):
        projectId = saveProject(self.connection, "Roof")
        app = Application(self.root, self.connection)
        app.openProjectMaterial(projectId, activate=False)
        self.root.geometry("1200x700")
        self.root.deiconify()
        self.root.update()
        charts = (app.expenseCategoryChart, app.projectChart,
                  app.projectChartTabs[projectId][0], *app.catalogCharts.values())
        for chart in charts:
            with self.subTest(chart=chart):
                app.monthlyTabs.select(chart)
                self.root.update()
                controls = chart.chartControls
                self.assertTrue(controls.winfo_ismapped())
                canvas = controls.toolbarCanvas
                self.assertLess(canvas.winfo_rooty(), chart.winfo_rooty())
                self.assertGreater(canvas.winfo_rootx(), app.monthlyTabs.winfo_rootx())
                tabY = canvas.winfo_rooty() - app.monthlyTabs.winfo_rooty() + canvas.winfo_height() // 2
                lastTabX = canvas.winfo_rootx() - app.monthlyTabs.winfo_rootx() - 6
                self.assertEqual(app.monthlyTabs.index(f"@{lastTabX},{tabY}"),
                                 app.monthlyTabs.index("end") - 1)
                self.assertTrue(chart.stackedControl.winfo_ismapped())
                self.assertTrue(chart.groupSmallOption.winfo_ismapped())
                self.assertTrue(chart.percentageEntry.winfo_ismapped())
                check = chart.stackedControl
                point = (check.winfo_rootx() + check.winfo_width() // 2,
                         check.winfo_rooty() + check.winfo_height() // 2)
                self.assertIs(self.root.winfo_containing(*point), check)
        self.assertTrue(app.projectChart.showFinished.get() is False)
        app.monthlyTabs.select(app.projectChart)
        self.root.update()
        app.projectChart.finishedOption.invoke()
        self.assertTrue(app.projectChart.showFinished.get())
        app.monthlyTabs.select(app.expenseCategoryChart)
        self.root.update()
        app.expenseCategoryChart.fixedOrderOption.invoke()
        self.assertFalse(app.expenseCategoryChart.fixedCategoryOrder.get())
        app.monthlyTabs.select(app.monthlyChart)
        self.root.update()
        self.assertFalse(any(panel[0].winfo_ismapped()
                             for panel in app.chartHeader.panels.values()))
        app.closeProjectMaterial(projectId)
        self.root.update()

    def testProjectChartsHaveNoSideLegend(self):
        projectId = saveProject(self.connection, "Roof")
        app = Application(self.root, self.connection)
        app.openProjectMaterial(projectId, activate=False)
        self.root.deiconify()
        for geometry in ("1200x700", "720x440"):
            self.root.geometry(geometry)
            for chart in (app.projectChart, app.projectChartTabs[projectId][0]):
                with self.subTest(geometry=geometry, chart=chart):
                    app.monthlyTabs.select(chart)
                    self.root.update()
                    self.assertFalse(hasattr(chart, "legend"))
                    self.assertFalse(chart.canvas.cget("yscrollcommand"))
                    self.assertFalse(any(isinstance(child, tk.Canvas)
                                         for child in chart.chartControls.winfo_children()))

    def testChartControlsOverflowAndCloseWithProjectTabs(self):
        projectId = saveProject(self.connection, "Roof")
        app = Application(self.root, self.connection)
        app.openProjectMaterial(projectId, activate=False)
        for index in range(5):
            identifier = saveProject(self.connection, f"Long project name {index}")
            app.openProjectMaterial(identifier, activate=False)
        self.root.geometry("720x500")
        self.root.deiconify()
        app.monthlyTabs.select(app.projectChartTabs[projectId][0])
        self.root.update()
        chart = app.projectChartTabs[projectId][0]
        self.assertTrue(app.chartHeader.panels[str(chart)][2].winfo_ismapped())
        self.assertTrue(chart.percentageEntry.winfo_ismapped())
        check = chart.stackedControl
        self.assertIs(self.root.winfo_containing(
            check.winfo_rootx() + check.winfo_width() // 2,
            check.winfo_rooty() + check.winfo_height() // 2), check)
        chart.smallPercentageText.set("4")
        chart.applySmallPercentage()
        self.assertEqual(app.projectChart.groupPercentage.get(), "4")
        self.root.geometry("1600x700")
        self.root.update()
        self.assertFalse(app.chartHeader.panels[str(chart)][2].winfo_ismapped())
        self.assertLess(chart.chartControls.toolbarCanvas.winfo_rooty(), chart.winfo_rooty())
        self.root.geometry("720x500")
        self.root.update()
        self.assertTrue(app.chartHeader.panels[str(chart)][2].winfo_ismapped())
        with patch.object(self.root, "report_callback_exception") as callbackError:
            app.closeProjectMaterial(projectId)
            self.root.update()
            callbackError.assert_not_called()
        self.assertFalse(chart.chartControls.winfo_exists())

    def testChartHeaderScrollsWithoutCoveringTabs(self):
        app = Application(self.root, self.connection)
        self.root.geometry("720x500")
        self.root.deiconify()
        app.monthlyTabs.select(app.projectChart)
        self.root.update()
        controls = app.projectChart.chartControls
        canvas = controls.toolbarCanvas
        self.assertTrue(controls.toolbarNext.winfo_ismapped())
        self.assertTrue(controls.toolbarPrevious.winfo_ismapped())
        nextButton = controls.toolbarNext
        self.assertIs(self.root.winfo_containing(
            nextButton.winfo_rootx() + nextButton.winfo_width() // 2,
            nextButton.winfo_rooty() + nextButton.winfo_height() // 2), nextButton)
        panel = canvas.master
        tabX = panel.winfo_rootx() - app.monthlyTabs.winfo_rootx() - 6
        tabY = panel.winfo_height() // 2
        self.assertEqual(app.monthlyTabs.index(f"@{tabX},{tabY}"),
                         app.monthlyTabs.index("end") - 1)
        self.assertIs(self.root.winfo_containing(
            app.monthlyTabs.winfo_rootx() + tabX,
            app.monthlyTabs.winfo_rooty() + tabY), app.monthlyTabs)
        oldPosition = canvas.xview()[0]
        controls.toolbarNext.invoke()
        self.root.update()
        self.assertGreater(canvas.xview()[0], oldPosition)
        controls.toolbarPrevious.invoke()
        self.root.update()
        self.assertEqual(canvas.xview()[0], 0)
        app.projectChart.percentageEntry.focus_force()
        self.root.update()
        entry = app.projectChart.percentageEntry
        self.assertLessEqual(entry.winfo_rootx() + entry.winfo_width(),
                             canvas.winfo_rootx() + canvas.winfo_width() + 1)
        self.assertIs(self.root.winfo_containing(
            entry.winfo_rootx() + entry.winfo_width() // 2,
            entry.winfo_rooty() + entry.winfo_height() // 2), entry)
        self.root.geometry("1600x700")
        self.root.update()
        self.assertFalse(controls.toolbarNext.winfo_ismapped())
        self.assertEqual(canvas.xview()[0], 0)

    def testChartHeaderRepositionsWhenProjectIsRenamed(self):
        projectId = saveProject(self.connection, "Roof")
        app = Application(self.root, self.connection)
        app.openProjectMaterial(projectId, activate=True)
        self.root.geometry("1200x600")
        self.root.deiconify()
        self.root.update()
        chart = app.projectChartTabs[projectId][0]
        oldX = chart.chartControls.toolbarCanvas.master.winfo_rootx()
        self.connection.execute("UPDATE projects SET name = ? WHERE id = ?",
                                ("A much longer project name", projectId))
        app.refresh()
        self.root.update()
        panel = chart.chartControls.toolbarCanvas.master
        self.assertGreater(panel.winfo_rootx(), oldX)
        self.assertFalse(app.chartHeader.panels[str(chart)][2].winfo_ismapped())

    def testTableControlsFollowTabsAndFitNarrowWindows(self):
        errorPatch = patch.object(self.root, "report_callback_exception")
        callbackError = errorPatch.start()
        self.addCleanup(errorPatch.stop)
        projectId = saveProject(self.connection, "Roof")
        app = Application(self.root, self.connection)
        app.openProjectMaterial(projectId, activate=False)
        materialFrame, materialView = app.projectMaterialTabs[projectId]
        tabs = (
            (app.listFrame, app.buttons),
            (app.monthlyFrame, app.monthlyTable.tabControls),
            (app.uniqueFrame, app.uniqueFrame.tabControls),
            (app.conceptsFrame, app.conceptsFrame.tabControls),
            (app.projectsFrame, app.projectBudgets.tabControls),
            (materialFrame, materialView.tabControls),
            (app.ticketsFrame, app.ticketsView.tabControls),
            (app.productsFrame, app.productsView.tabControls),
            (app.suppliersFrame, app.suppliersView.tabControls))
        self.root.geometry("720x600")
        self.root.deiconify()
        self.root.update()
        for frame, panel in tabs:
            with self.subTest(tab=app.tabs.tab(frame, "text")):
                app.tabs.select(frame)
                self.root.update()
                self.assertTrue(panel.winfo_ismapped())
                canvas = panel.toolbarCanvas
                self.assertGreaterEqual(canvas.winfo_rooty(), frame.winfo_rooty())
                self.assertEqual(len({widget.winfo_rooty() + widget.winfo_height() // 2
                                      for widget in panel.pack_slaves()}), 1)
                canvas.xview_moveto(1)
                self.root.update()
                last = panel.pack_slaves()[-1]
                self.assertLessEqual(last.winfo_rootx() + last.winfo_width(),
                                     canvas.winfo_rootx() + canvas.winfo_width() + 1)
        app.closeProjectMaterial(projectId)
        self.root.update()
        self.assertFalse(materialView.tabControls.winfo_exists())
        callbackError.assert_not_called()

    def testChartSummariesShareContextualControls(self):
        projectId = saveProject(self.connection, "Roof")
        app = Application(self.root, self.connection)
        app.openProjectMaterial(projectId, activate=False)
        self.root.geometry("720x600")
        self.root.deiconify()
        self.root.update()
        charts = (app.projectChart, app.projectChartTabs[projectId][0],
                  *app.catalogCharts.values())
        for chart in charts:
            with self.subTest(chart=chart):
                app.monthlyTabs.select(chart)
                self.root.update()
                self.assertTrue(chart.stackedControl.winfo_ismapped())
                if hasattr(chart, "summary"):
                    label = next(child for child in chart.chartControls.winfo_children()
                                 if isinstance(child, ttk.Label)
                                 and child.cget("textvariable") == str(chart.summary))
                    self.assertTrue(label.winfo_ismapped())
                canvas = chart.chartControls.toolbarCanvas
                self.assertLessEqual(canvas.winfo_rootx() + canvas.winfo_width(),
                                     app.monthlyTabs.winfo_rootx() + app.monthlyTabs.winfo_width())

    def testProductsKeepSupplierAndPriceDuplicates(self):
        saveProduct(
            self.connection, "Screw", "box", "10,00", "Supplier A")
        saveProduct(
            self.connection, "Screw", "box", "12,00", "Supplier B")
        products = productRows(self.connection)
        self.assertEqual(len(products), 2)
        self.assertEqual(
            {(product.supplier, product.unitPriceCents)
             for product in products},
            {("Supplier A", 1000), ("Supplier B", 1200)})
        self.assertEqual(
            [product.name for product in products],
            ["Screw", "Screw v2"])
        self.assertEqual(len(productChoices(products)), 2)
        with self.assertRaises(sqlite3.IntegrityError):
            with self.connection:
                self.connection.execute(
                    "INSERT INTO products "
                    "(concept, magnitude, unitPriceCents, supplier) "
                    "VALUES ('screw', 'box', 1500, 'Supplier C')")

    def testProductSanityFindsLinkedDataDifferences(self):
        productId = saveProduct(
            self.connection, "Hinges", "units", "2",
            "Hardware")
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Shop", "10")
        saveMovementItems(self.connection, 1, [
            Item(
                    "Hinges", "box", 300, "1",
                    supplier="Other", productId=productId),
            Item(
                    "Hinges", "box", 300, "1",
                    supplier="Other")])
        issues = findProductInconsistencies(self.connection)
        self.assertEqual(
            {issue[3] for issue in issues},
            {"Unit", "Price / unit", "Supplier"})
        self.assertEqual(len(issues), 6)
        app = Application(self.root, self.connection)
        with patch(
                "projectTickets.showProductSanity."
                "ProductSanityView") as sanity:
            app.openProductSanity()
        sanity.assert_called_once_with(
            app.window, app.connection)

    def testProductOpenNormalizesVisuallyDuplicateNames(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "products.sqlite3"
            connection = openDatabase(str(path))
            with connection:
                connection.execute(
                    "DROP INDEX products_unique_name")
                connection.execute(
                    "DROP INDEX products_unique_trimmed_name")
                connection.execute(
                    "DELETE FROM app_settings "
                    "WHERE key = 'product_catalog_normalized_v1'")
                connection.executemany(
                    "INSERT INTO products "
                    "(concept, magnitude, unitPriceCents, supplier) "
                    "VALUES (?, 'units', 100, '')",
                    (("Hinge",), ("Hinge  ",), (" Hinge ",)))
            connection.close()
            reopened = openDatabase(str(path))
            try:
                self.assertEqual(
                    [product.name for product in productRows(reopened)],
                    ["Hinge", "Hinge v2", "Hinge v3"])
                with self.assertRaises(sqlite3.IntegrityError):
                    with reopened:
                        reopened.execute(
                            "INSERT INTO products "
                            "(concept, magnitude, unitPriceCents, supplier) "
                            "VALUES (' hinge ', 'units', 200, '')")
            finally:
                reopened.close()

    def testProductEditWarnsAndUpdatesOrDuplicatesUsage(self):
        projectId = saveProject(
            self.connection, "Kitchen", "100")
        taskId = saveBudgetStep(
            self.connection, projectId, "Cabinets",
            "2026-12-01", 1, "20", "Planned")
        productId = saveProduct(
            self.connection, "Hinge", "units", "2",
            "Hardware")
        saveMovement(
            self.connection, "2026-12-04", "Gasto",
            "Hardware store", "4")
        saveMovementItems(
            self.connection, 1,
            [Item(
                "Hinge", "units", 200, "2",
                projectId, taskId,
                supplier="Hardware", productId=productId)])
        view = Application(
            self.root, self.connection).productsView
        view.editor = ttk.Entry(view.table)
        view.editorItem = str(productId)
        view.editorColumn = "unitPrice"
        view.editor.insert(0, "3")
        with patch.object(
                view, "confirmProductUsage",
                return_value="update") as warning:
            self.assertTrue(view.finishEdit())
        warning.assert_called_once()
        item = loadMovementItems(self.connection, 1)[0]
        self.assertEqual(item.unitPriceCents, 300)
        self.assertEqual(item.totalCents(), 600)
        self.assertEqual(
            projectStepRows(
                self.connection, projectId)[0][6], 600)
        view.editor = ttk.Entry(view.table)
        view.editorItem = str(productId)
        view.editorColumn = "unitPrice"
        view.editor.insert(0, "4")
        with patch.object(
                view, "confirmProductUsage",
                return_value="new"):
            self.assertTrue(view.finishEdit())
        products = productRows(self.connection)
        self.assertEqual(len(products), 2)
        self.assertEqual(
            {product.unitPriceCents for product in products},
            {300, 400})
        self.assertEqual(
            loadMovementItems(
                self.connection, 1)[0].unitPriceCents,
            300)

    def testProductUsageChoicesCloseOnFirstClick(self):
        productId = saveProduct(
            self.connection, "Hinge", "units", "2",
            "Hardware")
        view = Application(
            self.root, self.connection).productsView
        product = productRows(self.connection)[0]
        values = {
            "concept": "Hinge",
            "magnitude": "units",
            "unitPrice": "3,00 €",
            "supplier": "Hardware"}
        usage = [(1, "2026-12-04", "Ticket",
                  "Hinge", "2", 200, 400, "Kitchen", "Task",
                  "units", "Hardware", 400, 500, 1)]

        def chooseFirstWindow(label):
            def descendants(widget):
                result = []
                for child in widget.winfo_children():
                    result.append(child)
                    result.extend(descendants(child))
                return result
            def choose():
                windows = [
                    widget for widget in descendants(self.root)
                    if isinstance(widget, tk.Toplevel)
                    and widget.winfo_exists()]
                for window in windows:
                    for button in descendants(window):
                        if (isinstance(button, ttk.Button)
                                and button.cget("text") == label):
                            button.invoke()
                            return
                self.fail(f"{label} button not found")
            self.root.after(20, choose)
        for label, expected in (
                ("Update tickets", "update"),
                ("Create new product", "new"),
                ("Cancel", "cancel")):
            chooseFirstWindow(label)
            self.assertEqual(
                view.confirmProductUsage(
                    product, values, usage), expected)

    def testSuppliersSummarizeProductsTicketsAndItems(self):
        saveProduct(
            self.connection, "Hinges", "units", "2,50",
            "Hardware")
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Cabinet order", "30")
        saveMovementItems(self.connection, 1, [
            Item(
                "Hinges", "units", 250, "10",
                supplier="Hardware"),
            Item(
                "Other item", "units", 300, "1",
                supplier="Other"),
        ])
        ticket = ticketRows(self.connection)[0]
        saveTicket(
            self.connection, ticket.identifier, "Cabinet order",
            "Hardware")
        self.assertEqual(
            supplierRows(self.connection)[0][1:],
            ("Hardware", 1, 1, 1, 2500))
        app = Application(self.root, self.connection)
        self.assertEqual(
            len(app.suppliersView.table.get_children()), 3)
        self.assertIn(
            "__new", app.suppliersView.table.get_children())
        supplierId = supplierRows(self.connection)[0][0]
        for column in ("products", "tickets", "items", "spent"):
            app.tabs.select(app.suppliersFrame)
            event = Mock(x=10, y=10)
            with patch.object(
                    app.suppliersView.table, "identify_region",
                    return_value="cell"), patch.object(
                    app.suppliersView.table, "identify_row",
                    return_value=str(supplierId)), patch.object(
                    app.suppliersView.table, "identify_column",
                    return_value="#1"), patch.object(
                    app.suppliersView.table, "column",
                    return_value=column):
                app.suppliersView.openSupplierTickets(event)
            self.assertEqual(app.tabs.select(), str(app.ticketsFrame))
            self.assertTrue(
                app.ticketsView.ticketChoice.get().startswith(
                    "Supplier: Hardware"))
            self.assertEqual(
                len(app.ticketsView.items),
                2 if column == "tickets" else 1)
        app.suppliersView.editor = ttk.Entry(
            app.suppliersView.table)
        app.suppliersView.editorItem = "__new"
        app.suppliersView.editorItem = str(supplierId)
        app.suppliersView.editor.insert(0, "Renamed hardware")
        self.assertTrue(app.suppliersView.finishEdit())
        self.assertEqual(
            self.connection.execute(
                "SELECT supplier FROM products").fetchone(),
            ("Renamed hardware",))
        self.assertEqual(
            self.connection.execute(
                "SELECT supplier FROM tickets").fetchone(),
            ("Renamed hardware",))
        self.assertEqual(
            self.connection.execute(
                "SELECT supplier FROM movement_items").fetchone(),
            ("Renamed hardware",))
        app.suppliersView.editor = ttk.Entry(
            app.suppliersView.table)
        app.suppliersView.editor.insert(0, "New supplier")
        self.assertTrue(app.suppliersView.finishEdit())
        self.assertIn(
            "New supplier",
            [row[1] for row in supplierRows(self.connection)])

    def testFileClearMenuCanClearProjectDataOnly(self):
        projectId = saveProject(
            self.connection, "Roof", "1000")
        taskId = saveBudgetStep(
            self.connection, projectId, "Tiles",
            "2026-12-01", 3, "500", "Planned")
        productId = saveProduct(
            self.connection, "Tile", "m2", "10", "Hardware")
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Roof material", "10")
        saveMovementItems(self.connection, 1, [
            Item(
                "Tile", "m2", 1000, "1", projectId, taskId,
                supplier="Hardware", productId=productId)])
        app = Application(self.root, self.connection)
        fileMenu = app.menu.nametowidget(
            app.menu.entrycget(0, "menu"))
        clearMenu = fileMenu.nametowidget(
            fileMenu.entrycget(0, "menu"))
        self.assertEqual(
            [clearMenu.entrycget(index, "label")
             for index in range(0, 4)
             if clearMenu.type(index) != "separator"],
            ["Active database", "All databases", "Projects"])
        with patch(
                "manageDatabaseFiles.messagebox.askyesno",
                return_value=True):
            self.assertTrue(app.clearProjects())
        for table in (
                "projects", "project_budgets", "products",
                "tickets", "movement_items", "suppliers"):
            self.assertEqual(
                self.connection.execute(
                    f"SELECT COUNT(*) FROM {table}").fetchone()[0], 0)
        self.assertEqual(
            self.connection.execute(
                "SELECT COUNT(*) FROM movements").fetchone()[0], 1)

    def testProjectDataNeverChangesBankMovements(self):
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Bank row", "25",)
        with self.connection:
            self.connection.execute(
                "UPDATE movements SET account = 'Visa', "
                "duplicateAccepted = 1 WHERE id = 1")
        original = self.connection.execute(
            "SELECT * FROM movements ORDER BY id").fetchall()
        projectId = saveProject(
            self.connection, "Roof", "1000")
        taskId = saveBudgetStep(
            self.connection, projectId, "Tiles",
            "2026-12-01", 3, "500", "Planned")
        productId = saveProduct(
            self.connection, "Tile", "m2", "10", "Hardware")
        saveMovementItems(self.connection, 1, [
            Item(
                "Tile", "m2", 1000, "2", projectId, taskId,
                supplier="Hardware", productId=productId)])
        ticket = ticketRows(self.connection)[0]
        saveTicket(
            self.connection, ticket.identifier, "Roof ticket",
            "Hardware", "Notes")
        saveMovementProject(
            self.connection, 1, projectId, taskId)
        saveProduct(
            self.connection, "Tile XL", "m2", "12",
            "Hardware", productId, updateItems=True)
        deleteTask(self.connection, taskId)
        deleteProduct(self.connection, productId)
        deleteProject(self.connection, projectId)
        clearProjectData(self.connection)
        self.assertEqual(
            self.connection.execute(
                "SELECT * FROM movements ORDER BY id").fetchall(),
            original)

    def testProductUpdateCannotExceedAffectedTicket(self):
        productId = saveProduct(
            self.connection, "Tiles", "m2", "4")
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Limited ticket", "10")
        saveMovementItems(self.connection, 1, [
            Item(
                "Tiles", "m2", 400, "2",
                productId=productId)])
        with self.assertRaisesRegex(
                ValueError, "exceed the movement amount"):
            saveProduct(
                self.connection, "Tiles", "m2", "6",
                identifier=productId, updateItems=True)
        product = productRows(self.connection)[0]
        self.assertEqual(product.unitPriceCents, 400)
        self.assertEqual(
            loadMovementItems(
                self.connection, 1)[0].unitPriceCents, 400)

    def testDeletedReferencesStayVisibleAsUnknown(self):
        projectId = saveProject(self.connection, "Kitchen")
        taskId = saveBudgetStep(
            self.connection, projectId, "Cabinets",
            "2026-12-01", 10, "75", "Planned")
        productId = saveProduct(
            self.connection, "Hinges", "units", "2,50",
            "Hardware")
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Cabinet order", "25")
        saveMovementItems(self.connection, 1, [
            Item(
                "Hinges", "units", 250, "10",
                projectId, taskId, supplier="Hardware",
                productId=productId),
        ])
        supplierId = supplierRows(self.connection)[0][0]
        deleteProduct(self.connection, productId)
        deleteTask(self.connection, taskId)
        deleteSupplier(self.connection, supplierId)
        item = loadMovementItems(self.connection, 1)[0]
        self.assertEqual(item.concept, "Unknown")
        self.assertEqual(item.productId, -1)
        self.assertEqual(item.taskId, -1)
        self.assertEqual(item.supplier, "Unknown")
        view = TicketsView(
            self.root, self.connection, lambda: None)
        values = view.table.item("0", "values")
        self.assertEqual(values[1], "Unknown")
        self.assertEqual(values[2], "Unknown")
        self.assertEqual(values[8], "Unknown")
        deleteProject(self.connection, projectId)
        view.refresh()
        values = view.table.item("0", "values")
        self.assertEqual(values[7], "Unknown")
        self.assertEqual(values[8], "Unknown")

    def testProjectAndProductTabsInitialize(self):
        saveProject(self.connection, "Roof", "1000")
        saveProduct(
            self.connection, "Screw", "box", "10", "Supplier")
        app = Application(self.root, self.connection)
        app.tabs.select(app.projectsFrame)
        self.root.update()
        self.assertTrue(
            app.projectBudgets.page.table.get_children())
        app.tabs.select(app.productsFrame)
        self.root.update()
        self.assertEqual(
            len(app.productsView.table.get_children()), 2)
        self.assertIn(
            "__new", app.productsView.table.get_children())
        app.tabs.select(app.suppliersFrame)
        self.root.update()
        self.assertEqual(
            len(app.suppliersView.table.get_children()), 2)
        self.assertIn(
            "__new", app.suppliersView.table.get_children())

    def testProjectsAndProductsUseInlineNewRows(self):
        app = Application(self.root, self.connection)
        projects = app.projectBudgets
        self.assertIn("__new", projects.table.get_children())
        self.assertFalse(any(
            projects.table.item("__new", "values")))
        event = Mock(x=10, y=10)
        with patch.object(
                projects.table, "identify_region",
                return_value="cell"), patch.object(
                projects.table, "identify_row",
                return_value="__new"), patch.object(
                projects.table, "identify_column",
                return_value="#1"):
            projects.editCell(event)
        projects.editor.insert(0, "Roof")
        self.assertTrue(projects.finishEdit())
        projectRows = [
            item for item in projects.table.get_children()
            if item != "__new"]
        self.assertEqual(len(projectRows), 1)
        self.assertEqual(
            projects.table.set(projectRows[0], "project"), "Roof")
        with patch.object(
                projects.table, "identify_region",
                return_value="cell"), patch.object(
                projects.table, "identify_row",
                return_value=projectRows[0]), patch.object(
                projects.table, "identify_column",
                return_value="#1"), patch.object(
                projects.table, "bbox",
                return_value=(0, 0, 100, 20)):
            projects.editCell(event)
        self.assertEqual(projects.editorItem, projectRows[0])
        projects.cancelEdit()

        products = app.productsView
        self.assertIn("__new", products.table.get_children())
        self.assertFalse(any(
            products.table.item("__new", "values")))
        with patch.object(
                products.table, "identify_region",
                return_value="cell"), patch.object(
                products.table, "identify_row",
                return_value="__new"), patch.object(
                products.table, "identify_column",
                return_value="#1"):
            products.editCell(event)
        products.editor.insert(0, "Tile")
        self.assertTrue(products.finishEdit())
        productItems = [
            item for item in products.table.get_children()
            if item != "__new"]
        self.assertEqual(len(productItems), 1)
        self.assertEqual(
            products.table.set(productItems[0], "concept"), "Tile")

    def testNewProjectStaysInProjectsToEditBudget(self):
        app = Application(self.root, self.connection)
        projects = app.projectBudgets
        self.root.deiconify()
        app.tabs.select(app.projectsFrame)
        self.root.update()
        projects.startEdit("__new", "project")
        projects.editor.insert(0, "Roof")
        projects.editor.focus_force()
        self.root.update()
        projects.editor.event_generate("<Return>")
        self.root.update()
        project = next(
            row for row in projectRows(self.connection)
            if row[1] == "Roof")
        self.assertEqual(app.tabs.select(), str(app.projectsFrame))
        self.assertNotIn(project[0], getattr(app, "projectMaterialTabs", {}))
        self.assertEqual(
            (projects.editorItem, projects.editorColumn),
            (str(project[0]), "estimated"))
        projects.editor.delete(0, "end")
        projects.editor.insert(0, "100")
        self.assertTrue(projects.finishEdit())
        self.root.update()
        self.assertEqual(next(
            row[2] for row in projectRows(self.connection)
            if row[0] == project[0]), 10000)
        self.assertEqual(app.tabs.select(), str(app.projectsFrame))

    def testProductNameUsesProductColumnAndCanBeEdited(self):
        identifier = saveProduct(
            self.connection, "Tile", "m2", "10", "Supplier")
        app = Application(self.root, self.connection)
        products = app.productsView
        self.root.deiconify()
        self.root.geometry("1200x760")
        app.tabs.select(app.productsFrame)
        self.root.update()
        bounds = products.table.bbox(str(identifier), "concept")
        x, y, width, height = bounds
        self.assertTrue(
            products.table.heading("concept", "text").startswith("Product"))
        binding = products.table.bind("<Double-Button-1>")
        self.assertIn("editCell", binding)
        self.assertIn("doubleClickHeading", binding)
        event = Mock(
            x=x + width // 2, y=y + height // 2)
        with patch.object(
                products.table, "identify_region",
                return_value="cell"), patch.object(
                products.table, "identify_row",
                return_value=str(identifier)), patch.object(
                products.table, "identify_column",
                return_value="#1"), patch.object(
                products.table, "column",
                return_value="concept"):
            products.editCell(event)
        self.assertIsNotNone(products.editor)
        self.assertEqual(products.editorItem, str(identifier))
        self.assertEqual(products.editorColumn, "concept")
        products.editor.delete(0, "end")
        products.editor.insert(0, "Ceramic tile")
        self.assertTrue(products.finishEdit())
        self.assertEqual(
            productRows(self.connection)[0].concept, "Ceramic tile")

    def testProductSupplierTypingKeepsFocusUntilSaved(self):
        identifier = saveProduct(
            self.connection, "Tile", "m2", "10", "Supplier A")
        saveProduct(
            self.connection, "Glue", "kg", "4", "Supplier B")
        products = ProductsView(self.root, self.connection, lambda: None)
        products.pack(fill="both", expand=True)
        self.root.deiconify()
        self.root.update()
        self.root.focus_force()
        products.startEdit(str(identifier), "supplier")
        editor = products.editor
        self.root.update()
        self.assertEqual(str(self.root.tk.call("focus")), str(editor))
        editor.selection_range(0, "end")
        for character in "New supplier":
            keysym = "space" if character == " " else character
            editor.event_generate("<KeyPress>", keysym=keysym)
            editor.event_generate("<KeyRelease>", keysym=keysym)
            self.root.update()
            self.assertIs(products.editor, editor)
            self.assertEqual(str(self.root.tk.call("focus")), str(editor))
        self.assertEqual(editor.get(), "New supplier")
        with patch("tkinter.messagebox.askyesno", return_value=True):
            self.assertTrue(products.finishEdit())
        self.assertEqual(
            next(product for product in productRows(self.connection)
                 if product.identifier == identifier).supplier,
            "New supplier")

    def testProductChoicesFilterBeforeOpeningDropdown(self):
        identifier = saveProduct(
            self.connection, "Tile", "m2", "10", "Supplier A")
        saveProduct(
            self.connection, "Glue", "kg", "4", "Other")
        products = ProductsView(self.root, self.connection, lambda: None)
        products.pack(fill="both", expand=True)
        self.root.deiconify()
        self.root.update()
        self.root.focus_force()
        for column, text, expected in (
                ("supplier", "oth", "Other"),
                ("magnitude", "kg", "kg")):
            products.startEdit(str(identifier), column)
            editor = products.editor
            self.root.update()
            editor.selection_range(0, "end")
            for character in text:
                editor.event_generate("<KeyPress>", keysym=character)
                editor.event_generate("<KeyRelease>", keysym=character)
                self.root.update()
            self.assertEqual(editor.get(), text)
            self.assertIn(expected, editor.cget("values"))
            self.assertEqual(str(self.root.tk.call("focus")), str(editor))
            editor.tk.call("ttk::combobox::Post", editor)
            self.root.update()
            popup = editor.tk.call("ttk::combobox::PopdownWindow", editor)
            editor.tk.call(popup + ".f.l", "selection", "clear", 0, "end")
            index = list(editor.cget("values")).index(expected)
            editor.tk.call(popup + ".f.l", "selection", "set", index)
            editor.tk.call("ttk::combobox::LBSelected", popup + ".f.l")
            self.root.update()
            self.assertIsNone(products.editor)
            self.assertEqual(products.table.set(str(identifier), column), expected)

    def testProductSupplierSelectionCommitsImmediately(self):
        identifier = saveProduct(
            self.connection, "Tile", "m2", "10", "Supplier A")
        saveProduct(
            self.connection, "Glue", "kg", "4", "Supplier B")
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Tile order", "10")
        saveMovementItems(self.connection, 1, [
            Item(
                "Tile", "m2", 1000, "1",
                supplier="Supplier A", productId=identifier)])
        app = Application(self.root, self.connection)
        products = app.productsView
        self.root.deiconify()
        app.tabs.select(app.productsFrame)
        self.root.update()
        with patch.object(
                products.table, "bbox",
                return_value=(0, 0, 180, 22)):
            products.startEdit(str(identifier), "supplier")
        self.root.update()
        self.assertIsNotNone(products.editor)
        products.editor.set("Supplier B")
        with patch.object(
                products, "confirmProductUsage",
                return_value="update"):
            products.editor.event_generate("<<ComboboxSelected>>")
        self.assertIsNone(products.editor)
        self.assertEqual(
            products.table.set(str(identifier), "supplier"),
            "Supplier B")
        self.assertEqual(
            next(
                product for product in productRows(self.connection)
                if product.identifier == identifier).supplier,
            "Supplier B")
        self.assertEqual(app.tabs.select(), str(app.productsFrame))
        self.assertEqual(
            loadMovementItems(self.connection, 1)[0].supplier,
            "Supplier B")

    def testUnitPopupUsesSharedPersistentChoices(self):
        identifier = saveProduct(
            self.connection, "Tile", "m2", "10", "Supplier")
        units = unitNames(self.connection)
        self.assertTrue({"ml", "m", "m2"}.issubset(units))
        app = Application(self.root, self.connection)
        self.assertTrue(
            app.productsView.table.heading(
                "magnitude", "text").startswith("Unit"))
        self.assertTrue(
            app.ticketsView.table.heading(
                "magnitude", "text").startswith("Unit"))
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Ticket", "10")
        movementView = MovementItemsView(
            self.root, self.connection, 1, lambda: None)
        self.assertTrue(
            movementView.table.heading(
                "magnitude", "text").startswith("Unit"))
        movementView.window.destroy()
        with patch.object(
                app.productsView.table, "bbox",
                return_value=(0, 0, 180, 22)):
            app.productsView.startEdit(
                str(identifier), "magnitude")
        self.assertIsInstance(
            app.productsView.editor, ttk.Combobox)
        editor = app.productsView.editor
        editor.set("bags")
        self.assertTrue(app.productsView.finishEdit())
        self.assertIn("bags", unitNames(self.connection))
        self.assertEqual(
            next(
                product for product in productRows(self.connection)
                if product.identifier == identifier).magnitude,
            "bags")

    def testProjectDaysPersistAndRender(self):
        identifier = saveProject(
            self.connection, "Roof", days=12)
        app = Application(self.root, self.connection)
        projects = app.projectBudgets
        self.assertTrue(
            projects.table.heading("days", "text").startswith("Days"))
        self.assertEqual(
            projects.table.set(str(identifier), "days"), "12")
        projects.startEdit(str(identifier), "days")
        projects.editor.delete(0, "end")
        projects.editor.insert(0, "20")
        self.assertTrue(projects.finishEdit())
        self.assertEqual(
            self.connection.execute(
                "SELECT days FROM projects WHERE id = ?",
                (identifier,)).fetchone(), (20,))

    def testProjectTableShowsSpentPercent(self):
        identifier = saveProject(
            self.connection, "Roof", "100")
        materialId = saveMaterial(self.connection, identifier, "Tiles", budget="100")
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [
            Item("Roof materials", "units", 2500, "1",
                 projectId=identifier, materialId=materialId, ticketId=ticketId)])
        app = Application(self.root, self.connection)
        projects = app.projectBudgets
        self.assertEqual(projects.table["columns"], (
            "project", "days", "estimated", "spent", "remaining",
            "spentPercent", "progress", "lines"))
        self.root.deiconify()
        self.root.geometry("1200x760")
        app.tabs.select(app.projectsFrame)
        self.root.update()
        self.assertTrue(
            projects.table.heading(
                "spentPercent", "text").startswith("% Spent"))
        self.assertEqual(
            projects.table.set(str(identifier), "spentPercent"), "25.0%")
        self.root.update()
        projects.drawProgressCells()
        self.assertTrue(projects.progressCells)
        self.assertTrue(any(
            cell.itemcget(shape, "fill") == "#45a85a"
            for cell in projects.progressCells
            for shape in cell.find_all()))

    def testProjectTablesOmitBudgetPercent(self):
        firstId = saveProject(
            self.connection, "Roof", "250")
        secondId = saveProject(
            self.connection, "Kitchen", "750")
        saveMaterial(self.connection, firstId, "Tiles", budget="250")
        saveMaterial(self.connection, secondId, "Cabinets", budget="750")
        view = ProjectsView(
            self.root, self.connection, lambda: None,
            lambda projectId: None)
        materials = ProjectBudgetView(self.root, self.connection, firstId, lambda: None)
        for table in (view.table, materials.table):
            self.assertNotIn("budgetPercent", table["columns"])
            for row in table.get_children():
                self.assertEqual(len(table.item(row, "values")), len(table["columns"]))
        self.assertEqual(view.table.set(str(firstId), "estimated"), formatAmount(25000))
        self.assertEqual(view.table.set(str(secondId), "estimated"), formatAmount(75000))

    def testMovementItemUsesCatalogProduct(self):
        saveProduct(
            self.connection, "Shelf", "units", "10",
            "Supplier A")
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "OBRAMAT", "50")
        view = MovementItemsView(
            self.root, self.connection, 1, lambda: None)
        view.addItem()
        view.editor = ttk.Combobox(view.table)
        label = next(iter(view.products))
        view.editor.set(label)
        view.editorItem = 0
        view.editorColumn = "concept"
        view.applyProduct()
        self.assertEqual(view.items[0].concept, "Shelf")
        self.assertEqual(view.items[0].magnitude, "units")
        self.assertEqual(view.items[0].unitPriceCents, 1000)
        self.assertEqual(view.items[0].supplier, "Supplier A")
        view.addItem()
        view.editor = ttk.Entry(view.table)
        view.editor.insert(0, "Shelf")
        view.editorItem = 1
        view.editorColumn = "concept"
        self.assertTrue(view.finishEdit())
        self.assertEqual(view.items[1].magnitude, "units")
        self.assertEqual(view.items[1].unitPriceCents, 1000)
        self.assertEqual(view.items[1].supplier, "Supplier A")
        view.window.destroy()

    def testReferenceDecisionEnterSkipsNoneditableRows(self):
        view = CategoryReferenceView(self.root, self.connection, lambda: None, showSaved=False)
        table = view.referenceTable
        for item, status in (("first", "Update"), ("locked", "Already"), ("last", "Conflict")):
            table.insert("", "end", iid=item, values=("", "", "", "", "", "", status, "Omit"))
            view.displayed[item] = ("", "", "", "", "", status)
        with patch.object(table, "bbox", return_value=(0, 0, 180, 22)):
            view.openDecision("first")
            view.decisionEditor.set("Update")
            view.moveDecision()
            self.root.update()
            self.assertEqual(table.set("first", "decision"), "Update")
            self.assertEqual(view.decisionItem, "last")
            view.finishDecision()
        view.window.destroy()

    def testComparisonEnterMovesToNextEditableColumn(self):
        other = openDatabase(":memory:")
        self.addCleanup(other.close)
        view = CategoryComparisonView(
            self.root, self.connection, lambda: None,
            [("Parent", self.connection), ("Child", other)])
        rows = view.table.get_children()
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)):
            view.editCellAt(rows[0], "parent")
            view.moveEdit()
            self.root.update()
            self.assertEqual(view.editSession[:2], (rows[0], "child"))
            view.cancelEdit()
        view.window.destroy()

    def testComparisonTabInPopupMovesToNextEditableColumn(self):
        other = openDatabase(":memory:")
        self.addCleanup(other.close)
        view = CategoryComparisonView(
            self.root, self.connection, lambda: None,
            [("Parent", self.connection), ("Child", other)])
        view.window.update()
        row = view.table.get_children()[0]
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)):
            view.editCellAt(row, "parent")
            view.editor.configure(values=("COMIDA",))
            view.editor.tk.call("ttk::combobox::Post", view.editor)
            popup = view.editor.tk.call("ttk::combobox::PopdownWindow", view.editor)
            listbox = f"{popup}.f.l"
            view.editor.tk.call(listbox, "selection", "clear", 0, "end")
            view.editor.tk.call(listbox, "selection", "set", 0)
            view.editor.tk.call("focus", "-force", listbox)
            self.root.update()
            view.editor.tk.call("event", "generate", listbox, "<Tab>")
            self.root.update()
            self.assertEqual(view.editSession[:2], (row, "child"))
            view.cancelEdit()
        view.window.destroy()

    def testConflictEnterSkipsResolvedRowsAndKeepsInvalidInput(self):
        other = openDatabase(":memory:")
        self.addCleanup(other.close)
        for connection, category in ((self.connection, "A"), (other, "B")):
            connection.executemany("INSERT INTO concepts (name) VALUES (?)", [("A",), ("B",)])
            connection.executemany(
                "INSERT INTO concept_categories (description, category) VALUES (?, ?)",
                [("Coffee", category), ("Tea", category)])
        view = CategoryMappingsView(
            self.root, self.connection, lambda: None,
            [("Parent", self.connection), ("Child", other)])
        table = view.conflictTable
        rows = table.get_children()
        with patch.object(table, "bbox", return_value=(0, 0, 180, 22)), patch.object(
                view, "postConflictEditor"):
            view.openConflictEdit(rows[0], "source0")
            view.conflictEditor.set("unknown")
            with patch("manageCategoryMappings.messagebox.showerror") as error:
                view.moveConflictEdit()
            error.assert_called_once()
            self.assertEqual(view.conflictEditSession[:2], (rows[0], "source0"))
            view.conflictEditor.set("B")
            view.moveConflictEdit()
            self.assertEqual(view.conflictEditSession[2], "Parent")
            self.assertEqual(view.conflictEditSession[4], "Tea")
            view.cancelConflictEdit()
            self.root.update_idletasks()
        view.window.destroy()

    def testMovementEnterMovesAcrossEditableCellsAndRows(self):
        saveMovement(self.connection, "2024-01-01", "Gasto", "First", "10")
        saveMovement(self.connection, "2024-01-02", "Gasto", "Second", "20")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        table = app.table
        rows = table.get_children()
        with patch.object(table, "bbox", return_value=(0, 0, 180, 22)):
            app.openMovementConcept(table, rows[0])
            app.moveMovementEdit("description")
            self.root.update()
            self.assertEqual(app.movementCategoryEdit[4], int(rows[0]))
            app.moveMovementEdit("category")
            self.assertEqual(app.movementAmountEdit[3], rows[0])
            editor = app.movementAmountEdit[0]
            editor.delete(0, "end")
            editor.insert(0, "invalid")
            with patch("Expenses.messagebox.showerror") as error:
                app.moveMovementEdit("amount")
            error.assert_called_once()
            self.assertIs(app.movementAmountEdit[0], editor)
            editor.delete(0, "end")
            editor.insert(0, "10")
            app.moveMovementEdit("amount")
            self.assertEqual(app.movementConceptEdit[1], int(rows[1]))
            app.cancelMovementConceptEdit()

    def testMovementTabMovesAcrossEditableCellsAndRows(self):
        saveMovement(self.connection, "2024-01-01", "Gasto", "First", "10")
        saveMovement(self.connection, "2024-01-02", "Gasto", "Second", "20")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        self.root.deiconify()
        app.tabs.select(app.listFrame)
        self.root.update()
        table = app.table
        rows = table.get_children()
        with patch.object(table, "bbox", return_value=(0, 0, 180, 22)):
            app.openMovementConcept(table, rows[0])
            editor = app.movementConceptEdit[0]
            editor.focus_force()
            self.root.update()
            editor.event_generate("<Tab>")
            self.root.update()
            self.assertEqual(app.movementCategoryEdit[4], int(rows[0]))
            app.cancelMovementCategoryEdit()

    def testConceptCategoryEnterAndTabMoveToNextCategory(self):
        saveMovement(self.connection, "2024-01-01", "Gasto", "First", "10")
        saveMovement(self.connection, "2024-01-02", "Gasto", "Second", "20")
        saveMovement(self.connection, "2024-01-03", "Gasto", "Third", "30")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        app.tabs.select(app.uniqueFrame)
        self.root.geometry("1200x800")
        self.root.deiconify()
        self.root.update()
        table = app.conceptsTable
        rows = table.get_children()
        app.openConceptCategory(rows[0])
        self.root.update()
        for key, nextRow in (("<Return>", rows[1]), ("<Tab>", rows[2])):
            app.categoryValue.set("COMIDA")
            if key == "<Tab>":
                popup = app.categoryEntry.tk.call("ttk::combobox::PopdownWindow", app.categoryEntry)
                choices = f"{popup}.f.l"
                values = app.categoryEntry.tk.splitlist(app.categoryEntry.tk.call(choices, "get", 0, "end"))
                app.categoryEntry.tk.call(choices, "selection", "clear", 0, "end")
                app.categoryEntry.tk.call(choices, "selection", "set", values.index("COMIDA"))
                app.categoryEntry.tk.call("focus", "-force", choices)
                app.categoryEntry.tk.call("event", "generate", choices, key)
            else:
                app.categoryEntry.focus_force()
                app.categoryEntry.event_generate(key)
            self.root.update()
            self.assertTrue(app.categoryEntry.winfo_manager())
            self.assertEqual(app.conceptEditSelection, [nextRow])
        app.categoryValue.set("COMIDA")
        app.categoryEntry.focus_force()
        app.categoryEntry.event_generate("<Return>")
        self.root.update()
        self.assertFalse(app.categoryEntry.winfo_manager())
        self.assertEqual([table.set(row, "category") for row in rows], ["COMIDA"] * 3)

    def testConceptCategoryTypingFiltersAfterMoving(self):
        for day, name in (("01", "First"), ("02", "Second")):
            saveMovement(self.connection, f"2024-01-{day}", "Gasto", name, "10")
        app = Application(self.root, self.connection)
        app.tabs.select(app.uniqueFrame)
        self.root.geometry("1200x800")
        self.root.deiconify()
        self.root.update()
        rows = app.conceptsTable.get_children()
        app.openConceptCategory(rows[0])
        self.root.update()
        focus = self.root.tk.call("focus")
        self.root.tk.call("event", "generate", focus, "<KeyPress-Return>")
        self.root.tk.call("event", "generate", focus, "<KeyRelease-Return>")
        self.root.update()
        self.assertEqual(app.conceptEditSelection, [rows[1]])
        self.assertEqual(str(self.root.tk.call("focus")), str(app.categoryEntry))
        popup = app.categoryEntry.tk.call("ttk::combobox::PopdownWindow", app.categoryEntry)
        self.assertEqual(app.categoryEntry.tk.call("wm", "state", popup), "normal")
        choices = f"{popup}.f.l"
        counts = []
        for key in ("c", "o", "m"):
            focus = self.root.tk.call("focus")
            self.root.tk.call("event", "generate", focus, f"<KeyPress-{key}>")
            self.root.tk.call("event", "generate", focus, f"<KeyRelease-{key}>")
            self.root.update()
            counts.append(int(self.root.tk.call(choices, "size")))
        self.assertEqual(app.categoryEntry.get(), "COMIDA")
        self.assertGreater(counts[0], counts[1])
        self.assertGreater(counts[1], counts[2])
        self.assertEqual(self.root.tk.call("wm", "state", popup), "normal")

    def testConceptDescriptionIsReadOnly(self):
        saveMovement(self.connection, "2024-01-01", "Gasto", "Coffee", "1")
        app = Application(self.root, self.connection)
        app.tabs.select(app.uniqueFrame)
        self.root.geometry("1200x800")
        self.root.deiconify()
        self.root.update()
        table = app.conceptsTable
        item = app.conceptItems["Coffee"]
        x, y, width, height = table.bbox(item, "description")
        for time in (1000, 1100):
            table.event_generate("<ButtonPress-1>", x=x + width // 2, y=y + height // 2, time=time)
            table.event_generate("<ButtonRelease-1>", x=x + width // 2, y=y + height // 2, time=time + 10)
        self.root.update()
        self.assertFalse(app.conceptTextEditor.winfo_manager())
        self.assertIsNone(app.conceptTextEdit)

    def testMovementItemEnterMovesAcrossEditableCells(self):
        saveMovement(self.connection, "2026-12-03", "Gasto", "Shop", "10")
        view = MovementItemsView(self.root, self.connection, 1, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showMovementItems.openComboboxPopup"), patch(
                "showMovementItems.messagebox.askyesno", return_value=False):
            view.startTableEdit("__new", "concept")
            view.editor.delete(0, "end")
            view.editor.insert(0, "Tile")
            view.moveTableEdit(view.finishEdit)
            self.root.update()
            self.assertEqual((view.editorItem, view.editorColumn), ("0", "magnitude"))
            view.cancelEdit()
            view.startTableEdit("0", "units")
            view.moveTableEdit(view.finishEdit)
            self.assertEqual((view.editorItem, view.editorColumn), ("0", "project"))
            view.moveTableEdit(view.finishEdit)
            self.assertEqual((view.editorItem, view.editorColumn), ("__new", "concept"))
            view.cancelEdit()

    def testMovementItemTabOpensNextEditableCell(self):
        saveMovement(self.connection, "2026-12-03", "Gasto", "Shop", "10")
        view = MovementItemsView(self.root, self.connection, 1, lambda: None)
        view.window.update()
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showMovementItems.openComboboxPopup"), patch(
                "showMovementItems.messagebox.askyesno", return_value=False):
            view.startTableEdit("__new", "concept")
            view.editor.set("Tile")
            view.editor.focus_force()
            self.root.update()
            view.editor.event_generate("<Tab>")
            self.root.update()
            self.assertEqual((view.editorItem, view.editorColumn), ("0", "magnitude"))
            view.cancelEdit()
        view.window.destroy()

    def testItemPopupCreatesNewProjectAndProductOnConfirmation(self):
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "OBRAMAT", "50")
        view = MovementItemsView(
            self.root, self.connection, 1, lambda: None)
        view.addItem()
        view.editor = ttk.Entry(view.table)
        view.editor.insert(0, "Roof")
        view.editorItem = 0
        view.editorColumn = "project"
        with patch(
                "showMovementItems.messagebox.askyesno",
                return_value=True) as confirm:
            self.assertTrue(view.finishEdit())
        confirm.assert_called_once()
        self.assertIsNotNone(view.items[0].projectId)
        view.editor = ttk.Entry(view.table)
        view.editor.insert(0, "Tile")
        view.editorItem = 0
        view.editorColumn = "concept"
        with patch(
                "showMovementItems.messagebox.askyesno",
                return_value=True):
            self.assertTrue(view.finishEdit())
        self.assertIn(
            "Tile", [product.concept for product in
                     productRows(self.connection)])
        view.window.destroy()

    def testMovementItemsPersistSupplierAndShowTooltip(self):
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "OBRAMAT", "50")
        saveMovementItems(self.connection, 1, [
            Item(
                "Shelf", "units", 1000, "2",
                supplier="Supplier A")])
        item = loadMovementItems(self.connection, 1)[0]
        self.assertEqual(item.supplier, "Supplier A")
        app = Application(self.root, self.connection)
        tooltip = app.movementItemTooltipText(1)
        self.assertIn("Items: 1", tooltip)
        self.assertIn(
            "Shelf | 10,00 € / units | 2 units | Supplier A",
            tooltip)

    def testWholeMovementCanAssignToProjectBudget(self):
        roofId = saveProject(
            self.connection, "Roof", "10000")
        stepId = saveBudgetStep(
            self.connection, roofId, "Tiles",
            "2026-12-01", 10, "3000", "Planned")
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Roof materials", "50")
        bankRow = self.connection.execute(
            "SELECT * FROM movements WHERE id = 1").fetchone()
        saveMovementProject(
            self.connection, 1, roofId, stepId)
        item = loadMovementItems(self.connection, 1)[0]
        self.assertEqual(item.concept, "Cosas")
        self.assertEqual(item.units, "1")
        self.assertEqual(item.unitPriceCents, 5000)
        self.assertEqual(item.totalCents(), 5000)
        self.assertEqual(item.projectId, roofId)
        self.assertEqual(item.taskId, stepId)
        self.assertEqual(
            self.connection.execute(
                "SELECT * FROM movements WHERE id = 1").fetchone(),
            bankRow)
        self.assertEqual(
            projectRows(self.connection)[0][5], 5000)
        self.assertEqual(
            projectStepRows(self.connection, roofId)[0][6], 5000)

    def testMovementAssignmentUpdatesItemsAsCanonicalRelation(self):
        first = saveProject(self.connection, "First")
        second = saveProject(self.connection, "Second")
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Ticket", "10")
        saveMovementItems(
            self.connection, 1, [
                Item("Material", projectId=first)])
        saveMovementProject(self.connection, 1, second)
        item = loadMovementItems(self.connection, 1)[0]
        self.assertEqual(item.projectId, second)
        self.assertIsNone(
            self.connection.execute(
                "SELECT 1 FROM project_movements "
                "WHERE movementId = 1").fetchone())

    def testMovementItemsSplitAcrossProjectBudgets(self):
        shelves = saveProject(self.connection, "Shelves", "200")
        lights = saveProject(self.connection, "Lighting", "100")
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "OBRAMAT", "50")
        movementId = self.connection.execute(
            "SELECT id FROM movements").fetchone()[0]
        saveMovementItems(self.connection, movementId, [
            Item("Shelves", "units", 1000, "3", shelves),
            Item("Screws", "boxes", 500, "2", shelves),
            Item("Lamp", "units", 1000, "1", lights),
        ])
        items = loadMovementItems(self.connection, movementId)
        self.assertEqual(
            [item.totalCents() for item in items],
            [3000, 1000, 1000])
        rows = {
            row[0]: row for row in projectRows(self.connection)}
        self.assertEqual(rows[shelves][5], 4000)
        self.assertEqual(rows[lights][5], 1000)

    def testSetMovementItemsActionUsesCurrentMovement(self):
        saveMovement(
            self.connection, "2026-12-03", "Gasto", "OBRAMAT", "50")
        app = Application(self.root, self.connection)
        app.setMovementItems(1)
        self.assertEqual(app.tabs.select(), str(app.ticketsFrame))
        self.assertEqual(
            app.ticketsView.currentTicket.movementId, 1)
        self.assertIn("2026-12-03", app.ticketsView.ticketChoice.get())
        self.assertIn("OBRAMAT", app.ticketsView.ticketChoice.get())
        self.assertIn("50,00 €", app.ticketsView.ticketChoice.get())

    def testNewTasksAndProductsStayLastUntilRefresh(self):
        projectId = saveProject(
            self.connection, "Kitchen")
        saveBudgetStep(
            self.connection, projectId, "Zulu task",
            "2026-12-01", 1, "0", "Planned")
        window = tk.Toplevel(self.root)
        tasks = ProjectBudgetView(
            window, self.connection, projectId, lambda: None)
        tasks.editor = ttk.Entry(tasks.table)
        tasks.editorItem = "__new"
        tasks.editorColumn = "step"
        tasks.editor.insert(0, "Alpha task")
        self.assertTrue(tasks.finishEdit())
        self.assertEqual(
            [tasks.table.set(item, "step")
             for item in tasks.table.get_children()],
            ["Zulu task", "Alpha task", ""])
        tasks.refresh()
        self.assertEqual(
            [tasks.table.set(item, "step")
             for item in tasks.table.get_children()],
            ["Alpha task", "Zulu task", ""])

        saveProduct(
            self.connection, "Zulu product", "units", "1")
        productWindow = tk.Toplevel(self.root)
        products = ProductsView(
            productWindow, self.connection, lambda: None)
        products.editor = ttk.Entry(products.table)
        products.editorItem = "__new"
        products.editorColumn = "concept"
        products.editor.insert(0, "Alpha product")
        self.assertTrue(products.finishEdit())
        self.assertEqual(
            [products.table.set(item, "concept")
             for item in products.table.get_children()],
            ["Zulu product", "Alpha product", ""])
        products.refresh()
        self.assertEqual(
            [products.table.set(item, "concept")
             for item in products.table.get_children()],
            ["Alpha product", "Zulu product", ""])
        window.destroy()
        productWindow.destroy()

    def testProjectWithoutItemsDoesNotOpenTickets(self):
        projectId = saveProject(
            self.connection, "Empty project")
        app = Application(self.root, self.connection)
        app.tabs.select(app.projectsFrame)
        event = Mock(x=10, y=10)
        with patch.object(
                app.projectBudgets.table, "identify_region",
                return_value="cell"), patch.object(
                app.projectBudgets.table, "identify_row",
                return_value=str(projectId)), patch.object(
                app.projectBudgets.table, "identify_column",
                return_value="#4"), patch.object(
                app.projectBudgets.table, "column",
                return_value="spent"):
            app.projectBudgets.editCell(event)
        self.assertEqual(
            app.tabs.select(), str(app.projectsFrame))

    def testProjectSpentOpensAllRelatedTickets(self):
        projectId = saveProject(
            self.connection, "Kitchen")
        otherProjectId = saveProject(
            self.connection, "Garden")
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Hardware", "10")
        saveMovementItems(
            self.connection, 1,
            [Item("Hinges", projectId=projectId),
             Item("Plants", projectId=otherProjectId)])
        saveMovement(
            self.connection, "2026-12-04", "Gasto",
            "Lumber", "20")
        saveMovementItems(
            self.connection, 2,
            [Item("Wood", projectId=projectId)])
        saveMovement(
            self.connection, "2026-12-05", "Gasto",
            "Other", "5")
        saveMovementItems(
            self.connection, 3,
            [Item("Unrelated")])
        app = Application(self.root, self.connection)
        event = Mock(x=10, y=10)
        with patch.object(
                app.projectBudgets.table, "identify_region",
                return_value="cell"), patch.object(
                app.projectBudgets.table, "identify_row",
                return_value=str(projectId)), patch.object(
                app.projectBudgets.table, "identify_column",
                return_value="#4"), patch.object(
                app.projectBudgets.table, "column",
                return_value="spent"):
            app.projectBudgets.editCell(event)
        self.assertEqual(app.tabs.select(), str(app.ticketsFrame))
        view = app.ticketsView
        self.assertIn("Project: Kitchen (2 tickets)", view.ticketChoice.get())
        self.assertEqual(len(view.items), 2)
        self.assertEqual(
            {item.concept for item in view.items},
            {"Hinges", "Wood"})
        self.assertEqual(
            len({
                view.table.set(item, "ticket")
                for item in view.table.get_children()
                if item != "__new"}),
            2)
        view.editor = ttk.Entry(view.table)
        view.editor.insert(0, "2")
        view.editorItem = "0"
        view.editorColumn = "units"
        self.assertTrue(view.finishItemEdit())
        units = [
            item.units
            for movementId in (1, 2)
            for item in loadMovementItems(
                self.connection, movementId)]
        self.assertEqual(units, ["1", "1", "2"])

    def testProjectTaskItemsOpenOnlyMatchingTicketLines(self):
        projectId = saveProject(self.connection, "Kitchen")
        firstTask = saveBudgetStep(
            self.connection, projectId, "Cabinets",
            "2026-12-01", 1, "10", "Planned")
        secondTask = saveBudgetStep(
            self.connection, projectId, "Lighting",
            "2026-12-02", 1, "10", "Planned")
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Hardware", "10")
        saveMovementItems(
            self.connection, 1, [
                Item(
                    "Hinges", projectId=projectId,
                    taskId=firstTask),
                Item(
                    "Lamp", projectId=projectId,
                    taskId=secondTask)])
        app = Application(self.root, self.connection)
        app.openProjectTask(projectId, activate=False)
        taskView = app.projectTaskTabs[projectId][1]
        event = Mock(x=10, y=10)
        with patch.object(
                taskView.table, "identify_region",
                return_value="cell"), patch.object(
                taskView.table, "identify_row",
                return_value=str(firstTask)), patch.object(
                taskView.table, "identify_column",
                return_value="#8"), patch.object(
                taskView.table, "column",
                return_value="lines"):
            taskView.editAt(event)
        self.assertEqual(
            app.tabs.select(), str(app.ticketsFrame))
        self.assertEqual(
            app.ticketsView.ticketTaskId, firstTask)
        self.assertEqual(
            [item.concept for item in app.ticketsView.items],
            ["Hinges"])

    def testProjectItemsIncludeDirectlyAssignedMovement(self):
        projectId = saveProject(self.connection, "Kitchen")
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Detailed ticket", "30")
        saveMovementItems(
            self.connection, 1, [
                Item("Hinges", projectId=projectId),
                Item("Handles", projectId=projectId),
                Item("Screws", projectId=projectId)])
        saveMovement(
            self.connection, "2026-12-04", "Gasto",
            "Direct movement", "5")
        with self.connection:
            self.connection.execute(
                "INSERT INTO project_movements "
                "(projectId, movementId) VALUES (?, ?)",
                (projectId, 2))
        self.assertEqual(
            next(
                row for row in projectRows(self.connection)
                if row[0] == projectId)[6], 4)
        app = Application(self.root, self.connection)
        app.openProjectTickets(projectId)
        self.assertEqual(len(app.ticketsView.items), 4)
        self.assertEqual(
            sum(not item.concept
                for item in app.ticketsView.items), 1,
            [item.concept for item in app.ticketsView.items])
        self.assertTrue(
            self.connection.execute(
                "SELECT 1 FROM tickets WHERE movementId = 2"
            ).fetchone())

    def testNewTicketProductUsesLastSavedProjectAndTask(self):
        projectId = saveProject(
            self.connection, "Kitchen")
        taskId = saveBudgetStep(
            self.connection, projectId, "Cabinets",
            "2026-12-01", 1, "100", "Planned")
        saveProduct(
            self.connection, "Hinges", "units", "2,50",
            "Hardware")
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Shop", "100")
        saveMovementItems(self.connection, 1, [
            Item(
                "Wood", "units", 10000, "1",
                projectId=projectId, taskId=taskId)])
        view = TicketsView(
            self.root, self.connection, lambda: None)
        self.assertIsNone(view.defaultProjectId)
        self.assertIsNone(view.defaultTaskId)
        view.editor = ttk.Combobox(view.table)
        view.editor.set(next(iter(view.products)))
        view.editorItem = "__new"
        view.editorColumn = "product"
        self.assertTrue(view.applyProduct())
        self.assertEqual(view.items[-1].projectId, projectId)
        self.assertEqual(view.items[-1].taskId, taskId)

    def testTicketProductPopupAddsSelectedProduct(self):
        saveMovement(
            self.connection, "2026-12-03", "Gasto", "Shop", "10")
        productId = saveProduct(
            self.connection, "Hinges", "units", "2,50",
            "Hardware")
        saveMovementItems(self.connection, 1, [])
        view = TicketsView(
            self.root, self.connection, lambda: None)
        self.assertEqual(view.table.set("__new", "ticket"), "")
        with patch.object(
                view.table, "bbox",
                return_value=(0, 0, 180, 22)):
            view.startItemEdit("__new", "product")
        self.assertEqual(view.editor.bind("<FocusOut>"), "")
        view.editor.set(next(iter(view.products)))
        self.assertTrue(view.applyProduct())
        self.assertEqual(len(view.items), 1)
        self.assertEqual(view.items[0].productId, productId)
        self.assertEqual(
            view.items[0].ticketId, view.currentTicket.identifier)
        self.assertEqual(view.items[0].concept, "Hinges")
        self.assertEqual(view.items[0].units, "1")
        self.assertEqual(view.items[0].supplier, "Hardware")
        self.assertEqual(view.items[0].magnitude, "units")
        self.assertEqual(view.items[0].unitPriceCents, 250)
        self.assertEqual(
            view.table["columns"][:3],
            ("ticket", "product", "supplier"))
        self.assertEqual(
            view.table.heading("units", "text").split(" ▾")[0],
            "Quantity")
        self.assertEqual(
            loadMovementItems(self.connection, 1)[0].productId,
            productId)
        projectId = saveProject(
            self.connection, "Kitchen")
        taskId = saveBudgetStep(
            self.connection, projectId, "Cabinets",
            "2026-12-01", 1, "10", "Planned")
        view.loadReferenceCaches()
        view.defaultProjectId = projectId
        view.defaultTaskId = taskId
        view.draftItem = Item(
            ticketId=view.currentTicket.identifier)
        view.editor = ttk.Combobox(view.table)
        view.editor.set(next(iter(view.products)))
        view.editorItem = "__new"
        view.editorColumn = "product"
        self.assertTrue(view.applyProduct())
        self.assertEqual(view.items[-1].projectId, projectId)
        self.assertEqual(view.items[-1].taskId, taskId)
        view.editor = ttk.Entry(view.table)
        view.editor.insert(0, "Hinges")
        view.editorItem = "__new"
        view.editorColumn = "product"
        with patch(
                "showTickets.showNewProductDecision") as confirm:
            self.assertTrue(view.finishItemEdit())
        confirm.assert_not_called()
        self.assertEqual(view.items[1].productId, productId)
        self.assertEqual(view.items[1].supplier, "Hardware")
        self.assertEqual(view.items[1].magnitude, "units")
        self.assertEqual(view.items[1].unitPriceCents, 250)

    def testTicketCreatedProductCanBeEditedWithoutConfirmation(self):
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Shop", "20")
        saveMovementItems(self.connection, 1, [])
        view = TicketsView(
            self.root, self.connection, lambda: None)
        view.editor = ttk.Entry(view.table)
        view.editor.insert(0, "New tool")
        view.editorItem = "__new"
        view.editorColumn = "product"
        with patch(
                "showTickets.showNewProductDecision",
                return_value=True):
            self.assertTrue(view.finishItemEdit())
        productId = view.items[0].productId
        self.assertIsNotNone(productId)
        self.assertIn(productId, view.ticketCreatedProductIds)
        view.editor = ttk.Entry(view.table)
        view.editor.insert(0, "7,50")
        view.editorItem = "0"
        view.editorColumn = "unitPrice"
        with patch.object(
                view, "askProductChangeAction") as confirm:
            self.assertTrue(view.finishItemEdit())
        confirm.assert_not_called()
        self.assertEqual(view.items[0].productId, productId)
        self.assertEqual(
            next(
                product for product in productRows(self.connection)
                if product.identifier == productId).unitPriceCents,
            750)

    def testTicketComboboxesOpenWithoutQueriesAndTaskAppliesLocal(self):
        projectId = saveProject(
            self.connection, "Kitchen")
        taskId = saveBudgetStep(
            self.connection, projectId, "Cabinets",
            "2026-12-01", 1, "20", "Planned")
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Hardware", "10")
        saveMovementItems(
            self.connection, 1,
            [Item("Hinge", projectId=projectId)])
        changed = Mock()
        view = TicketsView(
            self.root, self.connection, changed)
        queries = []
        self.connection.set_trace_callback(queries.append)
        try:
            for column in (
                    "ticket", "project", "task", "magnitude",
                    "product", "supplier"):
                with patch.object(
                        view.table, "bbox",
                        return_value=(0, 0, 180, 22)):
                    view.startItemEdit("0", column)
                view.cancelItemEdit()
        finally:
            self.connection.set_trace_callback(None)
        self.assertFalse(queries)
        with patch.object(
                view.table, "bbox",
                return_value=(0, 0, 180, 22)):
            view.startItemEdit("0", "task")
        view.editor.set("Cabinets")
        self.assertTrue(view.finishItemEdit())
        self.assertEqual(view.items[0].taskId, taskId)
        self.assertIsNone(view.editor)
        changed.assert_not_called()
        self.root.update()
        changed.assert_called_once_with()

    def testTicketTaskPopupIgnoresStaleItemEditor(self):
        projectId = saveProject(
            self.connection, "Kitchen")
        taskId = saveBudgetStep(
            self.connection, projectId, "Cabinets",
            "2026-12-01", 1, "20", "Planned")
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Hardware", "10")
        saveMovementItems(
            self.connection, 1,
            [Item("Hinge", projectId=projectId)])
        view = TicketsView(
            self.root, self.connection, lambda: None)
        view.editor = ttk.Combobox(view.table)
        view.editorItem = "1"
        view.editorColumn = "product"
        with patch.object(
                view.table, "bbox",
                return_value=(0, 0, 180, 22)):
            view.startItemEdit("0", "task")
        self.assertEqual(view.editorItem, "0")
        self.assertEqual(view.editorColumn, "task")
        self.assertEqual(
            view.editor.cget("values"), ("Cabinets",))
        view.editor.set("Cabinets")
        self.assertTrue(view.finishItemEdit())
        self.assertEqual(view.items[0].taskId, taskId)

    def testTicketCreatesVersionForDuplicateProductName(self):
        saveMovement(
            self.connection, "2026-12-03", "Gasto", "Shop", "10")
        firstId = saveProduct(
            self.connection, "Hinges", "units", "2,50",
            "Hardware")
        saveMovementItems(self.connection, 1, [])
        view = TicketsView(
            self.root, self.connection, lambda: None)
        view.editor = ttk.Entry(view.table)
        view.editor.insert(0, "Hinges")
        view.editorItem = "__new"
        view.editorColumn = "product"
        with patch(
                "showTickets.showNewProductDecision",
                return_value=True):
            self.assertTrue(view.finishItemEdit())
        products = productRows(self.connection)
        self.assertEqual(
            [product.name for product in products],
            ["Hinges", "Hinges v2"])
        self.assertEqual(view.items[0].concept, "Hinges v2")
        self.assertNotEqual(view.items[0].productId, firstId)
        self.assertEqual(len(products), 2)

    def testTicketItemsCannotExceedMovementAmount(self):
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Limited movement", "10")
        with self.assertRaisesRegex(
                ValueError, "cannot exceed the movement amount"):
            saveMovementItems(self.connection, 1, [
                Item("Too much", "units", 1100, "1"),
            ])
        saveMovementItems(self.connection, 1, [
            Item("Exact", "units", 1000, "1"),
        ])
        self.assertEqual(
            loadMovementItems(self.connection, 1)[0].totalCents(),
            1000)

    def testTicketAmountWarningIsShownOnce(self):
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Limited movement", "1")
        saveMovementItems(
            self.connection, 1, [
                Item("Item", "units", 100, "1")])
        view = TicketsView(
            self.root, self.connection, lambda: None)
        view.editor = ttk.Entry(view.table)
        view.editor.insert(0, "2")
        view.editorItem = "0"
        view.editorColumn = "unitPrice"
        with patch(
                "showTickets.messagebox.showwarning") as warning:
            warning.side_effect = (
                lambda *args, **kwargs: view.finishItemEdit())
            self.assertTrue(view.finishItemEdit())
        warning.assert_called_once()
        self.assertEqual(view.items[0].units, "0.5")

    def testTicketItemQuantityCompletesMovementAfterWarning(self):
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Exact movement", "10")
        view = TicketsView(
            self.root, self.connection, lambda: None)
        view.createTicket(1)
        ticketId = view.currentTicket.identifier
        view.items = [
            Item(
                "First", "units", 600, "1",
                ticketId=ticketId)]
        view.draftItem = Item(
            "Second", "units", 500, "2",
            ticketId=ticketId)
        view.editor = ttk.Entry(view.table)
        view.editor.insert(0, "2")
        view.editorItem = "__new"
        view.editorColumn = "units"
        with patch(
                "showTickets.messagebox.showwarning") as warning:
            self.assertTrue(view.finishItemEdit())
        warning.assert_called_once()
        self.assertEqual(view.items[-1].units, "0.8")
        items = loadMovementItems(self.connection, 1)
        self.assertEqual(
            sum(item.totalCents() for item in items), 1000)

    def testNewTicketCanBeUnassigned(self):
        view = TicketsView(
            self.root, self.connection, lambda: None)
        view.showSupplierTickets("Hardware", "items")
        view.ticketChoice.set(view.newTicketLabel)
        view.selectTicket()
        self.assertIsNone(view.currentTicket)
        self.assertEqual(self.connection.execute(
            "SELECT COUNT(*) FROM tickets").fetchone(), (0,))
        self.assertIn("No movement", view.ticketChoice.get())
        self.assertIn("Remaining: N/A", view.itemSummary.get())
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("__new", "product")
        view.editor.set("Standalone")
        with patch("showTickets.showNewProductDecision", return_value=False):
            self.assertTrue(view.finishItemEdit())
        self.assertIsNone(view.currentTicket.movementId)
        self.assertEqual(
            view.currentTicket.name,
            f"Ticket #{view.currentTicket.identifier}")
        self.assertIn("No movement", view.ticketChoice.get())
        self.assertEqual(view.items[0].ticketId, view.currentTicket.identifier)
        view.items = [
            Item("Standalone", "units", 5000, "2")]
        saveTicketItems(
            self.connection, view.currentTicket.identifier,
            view.items)
        self.assertEqual(
            loadTicketItems(
                self.connection, view.currentTicket.identifier
            )[0].totalCents(), 10000)

    def testUnassignedTicketPersistsAndAcceptsMovementLater(self):
        view = TicketsView(
            self.root, self.connection, lambda: None)
        ticketId = view.createTicket()
        reloaded = TicketsView(
            self.root, self.connection, lambda: None)
        self.assertIn(
            ticketId, reloaded.tickets)
        self.assertIsNone(
            reloaded.tickets[ticketId].movementId)
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Assigned later", "10")
        window, table = reloaded.openMovementTicketChooser(ticketId)
        table.selection_set("1")
        with patch.object(
                reloaded, "onChange") as changed:
            self.assertEqual(
                reloaded.addSelectedMovementTicket(
                    table, window, ticketId),
                ticketId)
        changed.assert_called_once()
        assigned = ticketRows(self.connection)[0]
        self.assertEqual(assigned.identifier, ticketId)
        self.assertEqual(assigned.movementId, 1)
        self.assertEqual(assigned.name, "Assigned later")
        self.assertIsNotNone(
            reloaded.currentTicket)
        self.assertEqual(
            reloaded.currentTicket.movementId, 1)
        self.assertNotIn(
            "Ticket #", reloaded.ticketChoice.get())

    def testUnassignedTicketSurvivesDatabaseReopen(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "tickets.sqlite3"
            connection = openDatabase(str(path))
            ticketId = ensureTicket(connection, None)
            connection.close()
            connection = openDatabase(str(path))
            try:
                ticket = loadTicketById(
                    connection, ticketId)
                self.assertIsNotNone(ticket)
                self.assertIsNone(ticket.movementId)
            finally:
                connection.close()

    def testDeletingMovementKeepsTicketAndItems(self):
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Ticketed purchase", "10")
        saveMovementItems(self.connection, 1, [
            Item("Hinges", "units", 500, "2")])
        ticketId = ticketRows(self.connection)[0].identifier
        with self.connection:
            self.connection.execute(
                "DELETE FROM movements WHERE id = 1")
        ticket = loadTicketById(
            self.connection, ticketId)
        self.assertIsNone(ticket.movementId)
        self.assertEqual(
            [item.concept for item in loadTicketItems(
                self.connection, ticketId)],
            ["Hinges"])

    def testNewTicketKeepsEditingSubsequentItemFields(self):
        saveProduct(
            self.connection, "Tile", "m2", "10",
            "Builder")
        view = TicketsView(
            self.root, self.connection, lambda: None)
        view.createTicket()
        ticketId = view.currentTicket.identifier
        with patch.object(
                view.table, "bbox",
                return_value=(0, 0, 180, 22)), patch.object(
                view, "askProductChangeAction",
                return_value="edit"):
            view.startItemEdit("__new", "product")
            view.editor.set("Tile")
            self.assertTrue(view.finishItemEdit())
            for column, value in (
                    ("units", "2"),
                    ("unitPrice", "12,50"),
                    ("magnitude", "pieces")):
                view.startItemEdit("0", column)
                if hasattr(view.editor, "set"):
                    view.editor.set(value)
                else:
                    view.editor.delete(0, "end")
                    view.editor.insert(0, value)
                self.assertTrue(view.finishItemEdit())
        self.assertEqual(view.items[0].ticketId, ticketId)
        self.assertEqual(view.items[0].units, "2")
        self.assertEqual(view.items[0].unitPriceCents, 1250)
        self.assertEqual(view.items[0].magnitude, "pieces")
        self.assertEqual(
            view.ticketDisplayName(ticketId),
            f"Ticket #{ticketId} | No movement")
        self.assertIn(
            f"Ticket #{ticketId} | No movement",
            view.ticketPicker["values"])

    def testDraftTicketNameUsesMovementFromStart(self):
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Hardware", "10")
        view = TicketsView(
            self.root, self.connection, lambda: None)
        view.createTicket(1)
        view.renderItems()
        self.assertEqual(view.draftItem.ticketId, view.currentTicket.identifier)
        self.assertIn("Hardware", view.table.set("__new", "ticket"))
        self.assertEqual(
            view.table.set("__new", "product"), "")

    def testNewTicketItemCanChooseTicketBeforeProduct(self):
        projectId = saveProject(
            self.connection, "Kitchen")
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Hardware", "10")
        saveMovement(
            self.connection, "2026-12-04", "Gasto",
            "Tiles", "20")
        saveMovementProject(self.connection, 1, projectId)
        saveMovementProject(self.connection, 2, projectId)
        view = TicketsView(
            self.root, self.connection, lambda: None)
        view.showProjectTickets(projectId)
        self.assertFalse(any(view.table.item("__new", "values")))
        ticketId = view.scopeTicketIds[-1]
        with patch.object(
                view.table, "bbox",
                return_value=(0, 0, 180, 22)):
            view.startItemEdit("__new", "ticket")
        view.editor.set(view.ticketDisplayName(ticketId))
        self.assertTrue(view.finishItemEdit())
        self.assertEqual(view.draftItem.ticketId, ticketId)
        self.assertEqual(
            view.table.set("__new", "ticket"),
            view.ticketDisplayName(ticketId))

    def testTicketProductChangesCanEditOrCreateVersion(self):
        productId = saveProduct(
            self.connection, "Hinges", "units", "2,50",
            "Hardware")
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Hardware", "10")
        saveMovementItems(
            self.connection, 1, [
                Item(
                    "Hinges", "units", 250, "1",
                    supplier="Hardware", productId=productId)])
        view = TicketsView(
            self.root, self.connection, lambda: None)
        view.editor = ttk.Entry(view.table)
        view.editor.insert(0, "3")
        view.editorItem = "0"
        view.editorColumn = "unitPrice"
        with patch.object(
                view, "askProductChangeAction",
                return_value="edit") as ask:
            self.assertTrue(view.finishItemEdit())
        ask.assert_called_once()
        product = next(
            product for product in productRows(self.connection)
            if product.identifier == productId)
        self.assertEqual(product.unitPriceCents, 300)
        view.editor = ttk.Entry(view.table)
        view.editor.insert(0, "boxes")
        view.editorItem = "0"
        view.editorColumn = "magnitude"
        with patch.object(
                view, "askProductChangeAction",
                return_value="new"):
            self.assertTrue(view.finishItemEdit())
        products = productRows(self.connection)
        self.assertIn("Hinges v2", {
            product.name for product in products})
        self.assertEqual(view.items[0].concept, "Hinges v2")
        self.assertNotEqual(view.items[0].productId, productId)

    def testTicketProductEditShowsImpactAndUpdatesLinkedItems(self):
        productId = saveProduct(
            self.connection, "Hinges", "units", "2,50",
            "Hardware")
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "First ticket", "10")
        saveMovement(
            self.connection, "2026-12-04", "Gasto",
            "Second ticket", "10")
        for movementId in (1, 2):
            saveMovementItems(self.connection, movementId, [
                Item(
                    "Hinges", "units", 250, "1",
                    supplier="Hardware", productId=productId)])
        view = TicketsView(
            self.root, self.connection, lambda: None)
        editedItemId = view.items[0].identifier
        view.editor = ttk.Entry(view.table)
        view.editor.insert(0, "4")
        view.editorItem = "0"
        view.editorColumn = "unitPrice"
        with patch.object(
                view, "askProductChangeAction",
                return_value="update") as impact:
            self.assertTrue(view.finishItemEdit())
        usage = impact.call_args.args[2]
        self.assertEqual(len(usage), 1)
        self.assertNotEqual(usage[0][0], editedItemId)
        self.assertEqual(
            [product.unitPriceCents
             for product in productRows(self.connection)
             if product.identifier == productId],
            [400])
        self.assertEqual(
            [loadMovementItems(
                self.connection, movementId)[0].unitPriceCents
             for movementId in (1, 2)],
            [400, 400])

    def testTicketProductEditDialogClosesOnChoice(self):
        productId = saveProduct(
            self.connection, "Hinges", "units", "2,50",
            "Hardware")
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Hardware", "10")
        saveMovementItems(
            self.connection, 1, [
                Item(
                    "Hinges", "units", 250, "1",
                    supplier="Hardware", productId=productId)])
        view = TicketsView(
            self.root, self.connection, lambda: None)
        view.editor = ttk.Entry(view.table)
        view.editor.insert(0, "3")
        view.editorItem = "0"
        view.editorColumn = "unitPrice"

        def chooseEdit():
            dialog = next(
                child for child in view.winfo_children()
                if isinstance(child, tk.Toplevel)
                and child.title()
                == "Edit product and affected ticket items")
            def findButton(widget):
                for child in widget.winfo_children():
                    if (isinstance(child, ttk.Button)
                            and child.cget("text")
                            == "Update tickets"):
                        return child
                    found = findButton(child)
                    if found is not None: return found
                return None
            findButton(dialog).invoke()

        view.after_idle(
            view.after, 20, chooseEdit)
        self.assertTrue(view.finishItemEdit())
        self.assertFalse(any(
            isinstance(child, tk.Toplevel)
            and child.title() == "Edit product and affected ticket items"
            for child in view.winfo_children()))
        self.assertFalse(view.finishingItemEdit)

    def testDeleteNewTicketCancelsActiveItemEditor(self):
        view = TicketsView(
            self.root, self.connection, lambda: None)
        view.createTicket()
        ticketId = view.currentTicket.identifier
        view.editor = ttk.Entry(view.table)
        view.editorItem = "__new"
        view.editorColumn = "product"
        view.editor.insert(0, "Unfinished")
        view.editor.place(x=0, y=0, width=180, height=22)
        with patch(
                "showTickets.messagebox.askyesno",
                return_value=True):
            view.deleteSelected()
        self.assertEqual(
            self.connection.execute(
                "SELECT COUNT(*) FROM tickets WHERE id = ?",
                (ticketId,)).fetchone()[0], 0)
        self.assertIsNone(view.currentTicket)
        self.assertIsNone(view.editor)
        self.assertEqual(view.table.get_children(), ("__new",))

    def testTicketSupplierDoesNotOfferUnselectedProducts(self):
        saveMovement(
            self.connection, "2026-12-03", "Gasto", "Shop", "10")
        saveProduct(
            self.connection, "Hinges", "units", "2,50",
            "Hardware")
        saveProduct(
            self.connection, "Screws", "boxes", "4",
            "Hardware")
        saveMovementItems(self.connection, 1, [])
        view = TicketsView(
            self.root, self.connection, lambda: None)
        view.editor = ttk.Entry(view.table)
        view.editor.insert(0, "Hardware")
        view.editorItem = "__new"
        view.editorColumn = "supplier"
        with patch(
                "showTickets.messagebox.askyesno") as confirm:
            self.assertTrue(view.finishItemEdit())
        confirm.assert_not_called()
        self.assertEqual(view.items, [])
        self.assertEqual(loadMovementItems(self.connection, 1), [])
        self.assertEqual(len(productRows(self.connection)), 2)

    def testTicketAssignmentFillsOnlyEmptyItems(self):
        kitchenId = saveProject(self.connection, "Kitchen")
        otherId = saveProject(self.connection, "Other")
        taskId = saveBudgetStep(
            self.connection, kitchenId, "Cabinets",
            "2026-12-01", 10, "75", "Planned")
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Shop", "30")
        saveMovementItems(self.connection, 1, [
            Item("One"),
            Item("Two"),
            Item("Assigned", projectId=otherId),
        ])
        view = TicketsView(
            self.root, self.connection, lambda: None)
        view.editor = ttk.Entry(view.table)
        view.editor.insert(0, "Kitchen")
        view.editorItem = "0"
        view.editorColumn = "project"
        self.assertTrue(view.finishItemEdit())
        self.assertEqual(
            [item.projectId for item in view.items],
            [kitchenId, kitchenId, otherId])
        self.assertEqual(view.draftItem.projectId, kitchenId)
        view.editor = ttk.Entry(view.table)
        view.editor.insert(0, "Cabinets")
        view.editorItem = "0"
        view.editorColumn = "task"
        self.assertTrue(view.finishItemEdit())
        self.assertEqual(
            [item.taskId for item in view.items],
            [taskId, taskId, None])
        self.assertEqual(view.draftItem.taskId, taskId)

    def testDeletingTicketItemClearsTheDraftRow(self):
        projectId = saveProject(self.connection, "Kitchen")
        saveMovement(
            self.connection, "2026-12-03", "Gasto", "Shop", "10")
        saveMovementItems(
            self.connection, 1, [Item("Hinges", projectId=projectId)])
        view = TicketsView(
            self.root, self.connection, lambda: None)
        view.editor = ttk.Entry(view.table)
        view.editor.insert(0, "Kitchen")
        view.editorItem = "0"
        view.editorColumn = "project"
        self.assertTrue(view.finishItemEdit())
        self.assertEqual(view.draftItem.projectId, projectId)

        view.table.selection_set("0")
        with patch(
                "showTickets.messagebox.askyesno",
                return_value=True):
            view.deleteItems()

        self.assertEqual(view.items, [])
        self.assertEqual(
            self.connection.execute(
                "SELECT COUNT(*) FROM movement_items"
            ).fetchone(), (0,))
        self.assertEqual(view.table.set("__new", "project"), "")

    def testProductUpdateDoesNotChangeOtherTicketSuppliers(self):
        firstProduct = saveProduct(
            self.connection, "Hinges", "units", "2,50",
            "Hardware")
        secondProduct = saveProduct(
            self.connection, "Lamp", "units", "10",
            "Lighting")
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Mixed ticket", "12,50")
        saveMovementItems(self.connection, 1, [
            Item(
                "Hinges", "units", 250, "1",
                supplier="Hardware", productId=firstProduct),
            Item(
                "Lamp", "units", 1000, "1",
                supplier="Lighting", productId=secondProduct),
        ])
        ticket = ticketRows(self.connection)[0]
        saveTicket(
            self.connection, ticket.identifier, "Mixed ticket",
            "Multiple suppliers")
        saveProduct(
            self.connection, "Hinges plus", "units", "3",
            "Hardware Plus", firstProduct, updateItems=True)
        items = loadMovementItems(self.connection, 1)
        self.assertEqual(
            [(item.concept, item.supplier) for item in items],
            [("Hinges plus", "Hardware Plus"),
             ("Lamp", "Lighting")])
        self.assertEqual(
            ticketRows(self.connection)[0].supplier,
            "Multiple suppliers")

    def testProductUsageDialogShowsActionsInLargeWindow(self):
        productId = saveProduct(
            self.connection, "Hinges", "units", "2,50",
            "Hardware")
        product = next(
            product for product in productRows(self.connection)
            if product.identifier == productId)
        view = ProductsView(
            self.root, self.connection, lambda: None)
        observed = {}

        def inspectDialog():
            dialog = next(
                child for child in view.winfo_children()
                if isinstance(child, tk.Toplevel))
            buttons = []
            tables = []
            labels = []
            def collect(widget):
                for child in widget.winfo_children():
                    if isinstance(child, ttk.Button):
                        buttons.append(child)
                    if isinstance(child, ttk.Treeview):
                        tables.append(child)
                    if isinstance(child, ttk.Label):
                        labels.append(child)
                    collect(child)
            collect(dialog)
            affected = next(
                table for table in tables
                if len(table["columns"]) == 10)
            item = affected.get_children()[0]
            observed["price"] = affected.set(item, "price")
            observed["total"] = affected.set(item, "total")
            observed["status"] = affected.item(item, "tags")
            observed["productChanges"] = [
                (label.cget("text"), str(label.cget("foreground")))
                for label in labels if "→" in label.cget("text")]
            observed["size"] = (
                dialog.winfo_width(), dialog.winfo_height())
            observed["buttons"] = {
                button.cget("text"): button.winfo_ismapped()
                for button in buttons}
            next(
                button for button in buttons
                if button.cget("text") == "Update tickets").invoke()

        view.after(50, inspectDialog)
        choice = view.confirmProductUsage(
            product,
            {
                "concept": "Hinges plus",
                "magnitude": "units",
                "unitPrice": "3",
                "supplier": "Hardware",
            },
            [(1, "2026-12-03", "Ticket #1", "Hinges",
              "2", 250, 500, "Kitchen", "Task",
              "units", "Hardware", 500, 1000, 1)])
        self.assertEqual(choice, "update")
        self.assertGreaterEqual(observed["size"][0], 1000)
        self.assertGreaterEqual(observed["size"][1], 560)
        self.assertTrue(all(observed["buttons"].values()))
        self.assertEqual(
            set(observed["buttons"]),
            {"Update tickets", "Create new product", "Cancel"})
        self.assertEqual(
            observed["price"], "3,00 €")
        self.assertEqual(
            observed["total"], "6,00 €")
        self.assertIn(
            "amountRemaining", observed["status"])
        self.assertIn(
            ("2,50 € → 3,00 €", "#b42318"),
            observed["productChanges"])

    def testRelationCleanupAndTaskCountsStayConsistent(self):
        projectId = saveProject(self.connection, "Kitchen")
        taskId = saveBudgetStep(
            self.connection, projectId, "Cabinets",
            "2026-12-01", 10, "75", "Planned")
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Cabinet order", "25")
        saveMovementItems(self.connection, 1, [
            Item(
                "Hinges", "units", 250, "10",
                projectId, taskId),
        ])
        with self.connection:
            self.connection.execute(
                "INSERT INTO project_budget_movements "
                "(projectBudgetId, movementId) VALUES (?, ?)",
                (taskId, 1))
        task = projectStepRows(
            self.connection, projectId)[0]
        self.assertEqual(task[6], 2500)
        self.assertEqual(task[8], 1)
        ticketId = ticketRows(self.connection)[0].identifier
        with self.assertRaises(sqlite3.IntegrityError):
            with self.connection:
                self.connection.execute(
                    "INSERT INTO project_movements "
                    "(projectId, movementId) VALUES (999, 1)")
        with self.assertRaises(sqlite3.IntegrityError):
            with self.connection:
                self.connection.execute(
                    "INSERT INTO movement_items "
                    "(ticketId, concept, magnitude, unitPriceCents, "
                    "units, totalCents, supplier, productId) "
                    "VALUES (?, 'Invalid', 'units', 100, '1', 100, "
                    "'', 999)", (ticketId,))
        with self.connection:
            self.connection.execute(
                "DELETE FROM movements WHERE id = 1")
        self.assertEqual(
            self.connection.execute(
                "SELECT COUNT(*) FROM project_budget_movements "
                "WHERE movementId = 1").fetchone()[0], 0)
        self.assertEqual(
            self.connection.execute(
                "SELECT COUNT(*) FROM tickets "
                "WHERE movementId = 1").fetchone()[0], 0)

    def testTicketsOwnProductsAndInheritProjectTask(self):
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Hardware store", "25")
        projectId = saveProject(
            self.connection, "Kitchen", "100")
        taskId = saveBudgetStep(
            self.connection, projectId, "Cabinets",
            "2026-12-01", 10, "75", "Planned")
        productId = saveProduct(
            self.connection, "Hinges", "units", "2,50",
            "Hardware")
        saveMovementItems(self.connection, 1, [
            Item("Hinges", "units", 250, "10",
                 projectId, taskId, productId=productId),
        ])
        ticket = ticketRows(self.connection)[0]
        saveTicket(
            self.connection, ticket.identifier, "Cabinet fittings",
            "Hardware", "Cabinet order")
        stored = ticketRows(self.connection)[0]
        self.assertEqual(stored.itemCount, 1)
        self.assertEqual(stored.totalCents, 2500)
        self.assertEqual(
            loadMovementItems(self.connection, 1)[0].productId,
            productId)
        self.assertEqual(
            loadMovementItems(self.connection, 1)[0].ticketId,
            ticket.identifier)
        self.assertEqual(
            projectObjects(self.connection)[0].identifier, projectId)
        self.assertEqual(
            self.connection.execute(
                "SELECT projectId, projectBudgetId "
                "FROM movement_items").fetchone(),
            (None, taskId))
        with self.assertRaises(sqlite3.IntegrityError):
            with self.connection:
                self.connection.execute(
                    "UPDATE movement_items SET projectId = ?",
                    (projectId,))
        self.assertEqual(
            projectRows(self.connection)[0][5], 2500)
        self.assertEqual(
            projectStepRows(self.connection, projectId)[0][6], 2500)
        onTaskOpen = Mock()
        onReferenceOpen = Mock()
        view = TicketsView(
            self.root, self.connection, lambda: None, onTaskOpen,
            onReferenceOpen)
        self.assertEqual(
            view.table["columns"],
            ("ticket", "product", "supplier", "units", "magnitude",
             "unitPrice", "total", "project", "task"))
        self.assertEqual(
            view.ticketChoice.get(),
            "2026-12-03 | Cabinet fittings | "
            "Hardware store | 25,00 €")
        self.assertEqual(
            view.movementName(),
            "2026-12-03 | Hardware store | 25,00 €")
        with patch.object(
                view.table, "bbox",
                return_value=(0, 0, 160, 22)):
            view.startItemEdit("0", "project")
        self.assertEqual(
            str(view.editor.cget("state")), "readonly")
        self.assertEqual(view.editor.cget("values"), ("Kitchen",))
        view.cancelItemEdit()
        with patch.object(
                view.table, "bbox",
                return_value=(0, 0, 160, 22)):
            view.startItemEdit("0", "task")
        self.assertEqual(
            str(view.editor.cget("state")), "readonly")
        self.assertEqual(view.editor.cget("values"), ("Cabinets",))
        view.cancelItemEdit()
        self.assertIn("__new", view.table.get_children())
        self.assertFalse(any(
            view.table.item("__new", "values")))
        self.assertEqual(len(view.items), 1)
        view.editor = ttk.Entry(view.table)
        view.editor.insert(0, "Extra handle")
        view.editorItem = "__new"
        view.editorColumn = "product"
        with patch(
                "showTickets.showNewProductDecision",
                return_value=True):
            self.assertTrue(view.finishItemEdit())
        self.assertEqual(
            len(loadMovementItems(self.connection, 1)), 2)
        self.assertIn("__new", view.table.get_children())
        view.editor = ttk.Entry(view.table)
        view.editor.insert(0, "4")
        view.editorItem = "0"
        view.editorColumn = "unitPrice"
        with patch.object(
                view, "askProductChangeAction",
                return_value="edit"):
            self.assertTrue(view.finishItemEdit())
        product = next(
            item for item in productRows(self.connection)
            if item.name == "Hinges")
        self.assertEqual(
            product.unitPriceCents, 400)
        view.editor = ttk.Entry(view.table)
        view.editor.insert(0, "Hardware Plus")
        view.editorItem = "0"
        view.editorColumn = "supplier"
        with patch(
                "showTickets.messagebox.askyesno",
                return_value=True), patch.object(
                view, "askProductChangeAction",
                return_value="edit"):
            self.assertTrue(view.finishItemEdit())
        product = next(
            item for item in productRows(self.connection)
            if item.name == "Hinges")
        self.assertEqual(product.supplier, "Hardware Plus")
        self.assertEqual(
            ticketRows(self.connection)[0].supplier,
            "Hardware Plus")
        self.assertEqual(
            {item.supplier for item in loadMovementItems(
                self.connection, 1)},
            {"Hardware Plus"})
        self.assertEqual(
            view.draftItem.supplier, "Hardware Plus")
        onReferenceOpen.assert_not_called()
        event = Mock(x=10, y=10)
        with patch.object(
                view.table, "identify_region",
                return_value="cell"), patch.object(
                view.table, "identify_row",
                return_value="0"), patch.object(
                view.table, "identify_column",
                return_value="#8"), patch.object(
                view.table, "column", return_value="task"), patch.object(
                view, "startItemEdit") as edit:
            view.editItemAt(event)
        edit.assert_called_once_with("0", "task")
        onTaskOpen.assert_not_called()

    def testTicketsCreateTicketAndFocusNewItem(self):
        saveMovement(
            self.connection, "2026-12-04", "Gasto",
            "Hardware store", "25")
        changed = Mock()
        view = TicketsView(
            self.root, self.connection, changed)
        view.pack(fill="both", expand=True)
        self.root.update()
        self.assertIn(
            view.newTicketLabel,
            view.ticketPicker.cget("values"))
        with patch.object(
                view.table, "bbox",
                return_value=(0, 0, 100, 20)):
            identifier = view.createTicket(1)
            self.root.update()
        self.assertEqual(
            ticketRows(self.connection)[0].identifier,
            identifier)
        self.assertEqual(view.currentTicket.movementId, 1)
        self.assertIn("__new", view.table.get_children())
        self.assertEqual(view.editorItem, "__new")
        self.assertEqual(view.editorColumn, "product")
        self.assertIn("Amount: 0,00 €", view.itemSummary.get())
        self.assertIn("Remaining: 25,00 €", view.itemSummary.get())
        changed.assert_called_once_with()

    def testTicketChooserAddsSelectedMovement(self):
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "First purchase", "10")
        saveMovement(
            self.connection, "2026-12-04", "Gasto",
            "Second purchase", "20")
        saveMovement(
            self.connection, "2026-12-05", "Gasto",
            "Unassigned purchase", "30")
        saveMovement(
            self.connection, "2026-12-06", "Gasto",
            "Exceeded purchase", "10")
        saveMovementItems(self.connection, 1, [
            Item("Complete item", unitPriceCents=1000)])
        saveMovementItems(self.connection, 2, [
            Item("Partial item", unitPriceCents=1000)])
        saveMovementItems(self.connection, 4, [
            Item("Exceeded item", unitPriceCents=500)])
        with self.connection:
            self.connection.execute(
                "UPDATE movement_items SET totalCents = 1500 "
                "WHERE ticketId = "
                "(SELECT id FROM tickets WHERE movementId = 4)")
        view = TicketsView(
            self.root, self.connection, lambda: None)
        self.assertIn(
            view.chooseMovementTicketLabel,
            view.ticketPicker.cget("values"))
        window, table = view.openMovementTicketChooser()
        self.assertEqual(
            table.get_children(), ("4", "3", "2", "1"))
        self.assertNotIn(
            "movementOver", table.item("1", "tags"))
        self.assertIn(
            "movementExact", table.item("1", "tags"))
        self.assertIn(
            "movementRemaining", table.item("2", "tags"))
        self.assertIn(
            "movementOver", table.item("4", "tags"))
        self.assertNotIn(
            "movementRemaining", table.item("3", "tags"))
        self.assertEqual(
            str(table.tag_configure(
                "movementExact", "foreground")), "#15803d")
        self.assertEqual(
            str(table.tag_configure(
                "movementOver", "foreground")), "#b42318")
        self.assertEqual(
            str(table.tag_configure(
                "movementRemaining", "foreground")), "#222222")
        table.selection_set("1")
        with patch.object(
                view, "createTicket", return_value=7) as create:
            self.assertEqual(
                view.addSelectedMovementTicket(table, window), 7)
        create.assert_called_once_with(1)
        self.assertFalse(window.winfo_exists())

    def testAllTicketMovementsShowUnassignedItemsFirst(self):
        projectId = saveProject(
            self.connection, "Kitchen")
        taskId = saveBudgetStep(
            self.connection, projectId, "Cabinets",
            "2026-12-01", 1, "10", "Planned")
        saveMovement(
            self.connection, "2026-12-04", "Gasto",
            "First movement", "10")
        saveMovementItems(self.connection, 1, [
            Item("Assigned item", projectId=projectId)])
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Second movement", "10")
        saveMovementItems(self.connection, 2, [
            Item("Unassigned item")])
        saveMovement(
            self.connection, "2026-12-02", "Gasto",
            "Third movement", "10")
        saveMovementItems(self.connection, 3, [
            Item("Task item", taskId=taskId)])
        view = TicketsView(
            self.root, self.connection, lambda: None)
        self.assertEqual(
            view.ticketPicker.cget("values")[:3],
            (view.allMovementsLabel, view.newTicketLabel,
             view.chooseMovementTicketLabel))
        view.ticketChoice.set(view.allMovementsLabel)
        view.selectTicket()
        self.assertEqual(
            [item.concept for item in view.items],
            ["Unassigned item", "Assigned item", "Task item"])
        self.assertIn(
            "All tickets (3 tickets)",
            view.ticketChoice.get())

    def testMovementSplitInOtherSqlDisablesDatabaseCopy(self):
        app = Application(self.root, self.connection)
        with patch.object(app, "openMovementDecomposition") as opened:
            menu = tk.Menu(app.table)
            with patch("Expenses.tk.Menu",
                       return_value=menu), \
                 patch.object(menu, "post"):
                saveMovement(
                    self.connection, "2026-12-01", "Gasto", "Move", "1")
                app.refresh()
                event = Mock(
                    widget=app.table, x=10, y=10, x_root=10, y_root=10)
                with patch.object(
                        app.table, "identify_region",
                        return_value="cell"), \
                     patch.object(
                        app.table, "identify_row",
                        return_value="1"):
                    app.showOriginalConceptMenu(event)
                command = menu.entrycget(
                    next(index for index in range(menu.index("end") + 1)
                         if menu.type(index) == "command"
                         and menu.entrycget(index, "label")
                         == "Split in other SQL..."),
                    "command")
                menu.tk.call(command)
        opened.assert_called_once_with(
            initialMovements=[1], createNewDatabase=False,
            splitInOtherSql=True)

    def testMovementConceptKeepsBankDescription(self):
        saveMovement(self.connection, "2024-01-02", "Gasto", "BANK ORIGINAL 123", "1")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        self.root.deiconify()
        self.root.update()
        item = "1"
        x, y, width, height = app.table.bbox(item, "description")
        event = Mock(x=x + width // 2, y=y + height // 2, widget=app.table)
        app.editMovementConcept(event)
        editor = app.movementConceptEditors[app.table]
        editor.delete(0, "end")
        editor.insert(0, "Coffee")
        self.assertTrue(app.finishMovementConceptEdit())
        self.assertEqual(getMovements(self.connection)[0][3], "BANK ORIGINAL 123")
        self.assertEqual(self.connection.execute(
            "SELECT concept FROM movement_concepts WHERE movementId = 1").fetchone(), ("Coffee",))
        self.assertEqual(
            app.table.set(item, "description"),
            "Coffee (Original: BANK ORIGINAL 123)")
        app.tabs.select(app.uniqueFrame)
        self.root.update()
        conceptItem = app.conceptItems["Coffee"]
        x, y, width, height = app.conceptsTable.bbox(conceptItem, "description")
        app.editConceptText(Mock(
            x=x + width // 2, y=y + height // 2, widget=app.conceptsTable))
        app.conceptTextEditor.delete(0, "end")
        app.conceptTextEditor.insert(0, "Coffee renamed")
        self.assertTrue(app.finishConceptTextEdit())
        self.assertEqual(getMovements(self.connection)[0][3], "BANK ORIGINAL 123")
        self.assertIn("Coffee renamed", app.conceptItems)

    def testRenamedConceptCategoryDoesNotAffectUnrenamedMovements(self):
        saveMovement(self.connection, "2024-01-01", "Gasto", "Aportacion Dani", "1")
        saveMovement(self.connection, "2024-01-02", "Gasto", "Aportacion Dani", "2")
        saveMovement(self.connection, "2024-01-03", "Gasto", "Aportacion Dani", "3")
        self.connection.execute(
            "UPDATE concept_categories SET category = 'COMUN' "
            "WHERE description = 'Aportacion Dani'")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        self.root.deiconify()
        self.root.update()
        for identifier in ("1", "2"):
            x, y, width, height = app.table.bbox(identifier, "description")
            app.editMovementConcept(Mock(
                x=x + width // 2, y=y + height // 2, widget=app.table))
            editor = app.movementConceptEditors[app.table]
            editor.delete(0, "end")
            editor.insert(0, "Pont")
            self.assertTrue(app.finishMovementConceptEdit())
        app.tabs.select(app.uniqueFrame)
        self.root.update()
        item = app.conceptItems["Pont"]
        app.conceptEditSelection = [item]
        app.conceptSelected = "Pont"
        app.conceptConnection = self.connection
        app.conceptInitialValue = "COMUN"
        app.categoryValue.set("ALQUILER")
        self.assertTrue(app.saveCategory())
        app.refresh()
        self.assertEqual(
            self.connection.execute(
                "SELECT category FROM concept_categories "
                "WHERE description = 'Pont'").fetchone(),
            ("ALQUILER",))
        self.assertEqual(app.movementCategory(1, "Aportacion Dani"), "ALQUILER")
        self.assertEqual(app.movementCategory(2, "Aportacion Dani"), "ALQUILER")
        self.assertEqual(app.movementCategory(3, "Aportacion Dani"), "COMUN")
        item = app.conceptItems["Pont"]
        x, y, width, height = app.conceptsTable.bbox(item, "description")
        app.editConceptText(Mock(
            x=x + width // 2, y=y + height // 2,
            widget=app.conceptsTable))
        app.conceptTextEditor.delete(0, "end")
        app.conceptTextEditor.insert(0, "Pont Casa")
        self.assertTrue(app.finishConceptTextEdit())
        self.assertEqual(
            dict(self.connection.execute(
                "SELECT movementId, concept FROM movement_concepts")),
            {1: "Pont Casa", 2: "Pont Casa"})

    def testMovementConceptEditorUsesLatestNameAndRestoresOriginal(self):
        saveMovement(
            self.connection, "2024-01-01", "Gasto",
            "BANK ORIGINAL 123", "1")
        self.connection.execute(
            "INSERT INTO movement_concepts (movementId, concept) "
            "VALUES (1, 'Pont')")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        self.root.deiconify()
        self.root.update()
        x, y, width, height = app.table.bbox("1", "description")
        app.editMovementConcept(Mock(
            x=x + width // 2, y=y + height // 2, widget=app.table))
        editor = app.movementConceptEditors[app.table]
        self.assertEqual(editor.get(), "Pont")
        editor.delete(0, "end")
        editor.insert(0, "bank   original 123")
        self.assertTrue(app.finishMovementConceptEdit())
        self.assertIsNone(self.connection.execute(
            "SELECT concept FROM movement_concepts "
            "WHERE movementId = 1").fetchone())
        self.assertEqual(
            app.table.set("1", "description"), "BANK ORIGINAL 123")

    def testMovementConceptEditorOnlyChangesClickedRepeatedConcept(self):
        saveMovement(
            self.connection, "2024-01-01", "Gasto",
            "BANK ORIGINAL ONE", "1")
        saveMovement(
            self.connection, "2024-01-02", "Gasto",
            "BANK ORIGINAL TWO", "2")
        self.connection.executemany(
            "INSERT INTO movement_concepts (movementId, concept) "
            "VALUES (?, 'Coffee')",
            ((1,), (2,)))
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        self.root.deiconify()
        self.root.update()
        app.table.selection_set("1")
        app.table.set(
            "2", "description",
            "Coffee current (Original: BANK ORIGINAL TWO)")
        x, y, width, height = app.table.bbox("2", "description")
        app.editMovementConcept(Mock(
            x=x + width // 2, y=y + height // 2, widget=app.table))
        editor = app.movementConceptEditors[app.table]
        self.assertEqual(app.table.selection(), ("2",))
        self.assertEqual(editor.get(), "Coffee current")
        editor.delete(0, "end")
        editor.insert(0, "Coffee two")
        self.assertTrue(app.finishMovementConceptEdit())
        self.assertEqual(
            dict(self.connection.execute(
                "SELECT movementId, concept FROM movement_concepts")),
            {1: "Coffee", 2: "Coffee two"})
        self.assertEqual(
            app.table.set("2", "description"),
            "Coffee two (Original: BANK ORIGINAL TWO)")

    def testSplitMovementConceptEditorKeepsSplitOriginal(self):
        saveMovement(
            self.connection, "2024-01-01", "Gasto",
            "CHILD MARKET", "1")
        self.connection.execute(
            "INSERT INTO movement_concepts (movementId, concept) "
            "VALUES (1, 'Coffee')")
        self.connection.execute(
            "INSERT INTO decomposition_original_movements "
            "(movementId, date, type, description, cents, account, "
            "duplicateAccepted, originalConcept) "
            "VALUES (99, '2024-01-01', 'Gasto', 'BANK ORIGINAL', "
            "100, '', 0, 'BANK ORIGINAL')")
        self.connection.execute(
            "INSERT INTO decomposition_created_movements "
            "(movementId, createdMovementId) VALUES (99, 1)")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        self.root.deiconify()
        self.root.update()
        self.assertEqual(
            app.table.set("1", "description"),
            "Coffee (Split: BANK ORIGINAL)")
        x, y, width, height = app.table.bbox("1", "description")
        app.editMovementConcept(Mock(
            x=x + width // 2, y=y + height // 2, widget=app.table))
        editor = app.movementConceptEditors[app.table]
        self.assertEqual(editor.get(), "Coffee")
        editor.delete(0, "end")
        editor.insert(0, "Coffee renamed")
        self.assertTrue(app.finishMovementConceptEdit())
        self.assertEqual(
            app.table.set("1", "description"),
            "Coffee renamed (Split: BANK ORIGINAL)")

    def testSelectedMovementRefreshesAfterCategoryChange(self):
        saveMovement(self.connection, "2024-01-02", "Gasto", "Coffee", "1")
        self.connection.execute("INSERT INTO concepts (name) VALUES ('Food')")
        self.connection.execute("INSERT INTO concepts (name) VALUES ('Travel')")
        self.connection.execute("UPDATE concept_categories SET category = 'Food' WHERE description = 'Coffee'")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        app.selectMonthlyMovements(None, "Gasto", "Food", {"Food"})
        self.assertEqual(app.table.get_children(), ("1",))
        app.tableFilter.toggleCell("1", "amount")
        self.assertIn(("1", "amount"), app.tableFilter.selectedCells)
        app.tabs.select(app.monthlyFrame)
        app.tabs.select(0)
        self.assertIn(("1", "amount"), app.tableFilter.selectedCells)
        self.assertTrue(app.applyCategoryAssignments(["Coffee"], "Travel"))
        self.assertEqual(app.table.get_children(), ())

    def testSelectedTabsNeverStayEmpty(self):
        saveMovement(self.connection, "2024-01-02", "Gasto", "Coffee", "1")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        app.selectedMonths.clear()
        app.selectedMonth = None
        app.updateMonthlyDetail()
        self.assertEqual(app.monthlyTable.table.get_children(), ("0",))
        self.assertEqual(app.table.get_children(), ("1",))

    def testDynamicSummaryStaysOnOneScrollableLine(self):
        view = MonthlyTotalsTable(self.root, onAllMonths=lambda: None)
        view.pack(fill="both", expand=True)
        view.setDynamicData([("2024-01", 10051, 2550)], [], [], {})
        self.root.geometry("1600x400")
        self.root.deiconify()
        self.root.update()
        options = view.groupUnitChoice.master
        summary, total = view.compactSummaryLabel, view.periodSummaryLabel
        group = summary.master
        self.assertEqual(summary.winfo_rooty(), total.winfo_rooty())
        self.assertIn("Income: 100,51 €", total.getvar(total.cget("textvariable")))
        self.root.geometry("500x400")
        self.root.update()
        self.assertEqual(summary.winfo_rooty(), total.winfo_rooty())
        self.assertIn("Selected: 0", summary.getvar(summary.cget("textvariable")))
        self.assertIn("Income: 100,51 €", total.getvar(total.cget("textvariable")))
        self.assertIn("Income: 100,51 €", view.periodSummary.get())
        self.assertTrue(options.toolbarScrollbar.winfo_ismapped())
        options.toolbarCanvas.xview_moveto(1)
        self.root.update()
        self.assertLessEqual(group.winfo_rootx() + group.winfo_width(),
                             options.toolbarCanvas.winfo_rootx() + options.toolbarCanvas.winfo_width() + 1)
        self.root.geometry("280x400")
        self.root.update()
        self.assertTrue(summary.winfo_ismapped())
        self.assertTrue(total.winfo_ismapped())
        self.root.geometry("1600x400")
        self.root.update()
        self.assertIn("Income: 100,51 €", total.getvar(total.cget("textvariable")))

    def testAdjacentToolbarSummariesHaveSeparators(self):
        app = Application(self.root, self.connection)
        self.root.geometry("1600x600")
        self.root.deiconify()
        self.root.update()

        def labelsText(controls):
            texts = []
            for label in controls.winfo_children():
                if not isinstance(label, ttk.Label): continue
                variable = label.cget("textvariable")
                text = label.getvar(variable) if variable else label.cget("text")
                if text: texts.append(str(text).strip())
            return " ".join(texts)

        self.assertIn("All movements |  Total: 0,00 € | Items: 0", labelsText(app.buttons))
        app.tabs.select(app.uniqueFrame)
        self.root.update()
        self.assertIn("Uncategorized: 0 | Selected: 0", labelsText(app.uniqueFrame.tabControls))
        saveMovement(self.connection, "2024-01-05", "Gasto", "Shop", "5")
        app.refresh()
        app.setRecentPeriod(0)
        app.tabs.select(app.listFrame)
        app.table.selection_set("1")
        self.root.geometry("720x500")
        self.root.update()
        self.assertIn("Total: 5,00 € | Items: 1", labelsText(app.buttons))
        self.assertIn("Selected: 1", labelsText(app.buttons))
        canvas = app.buttons.toolbarCanvas
        canvas.xview_moveto(1)
        self.root.update()
        separator = next(child for child in app.buttons.winfo_children()
                         if isinstance(child, ttk.Label) and child.cget("text") == "|")
        self.assertIs(self.root.winfo_containing(
            separator.winfo_rootx() + separator.winfo_width() // 2,
            separator.winfo_rooty() + separator.winfo_height() // 2), separator)

    def testDynamicEmptyMessageAppearsAfterSelection(self):
        view = MonthlyTotalsTable(self.root, onAllMonths=lambda: None)
        view.pack(fill="both", expand=True)
        self.root.geometry("1600x400")
        self.root.deiconify()
        view.setDynamicData([], [], [], {})
        self.root.update()
        controls = view.tabControls.pack_slaves()
        self.assertIs(controls[controls.index(view.allMonthsButton) + 1], view.selectAllButton)
        summary = view.compactSummaryLabel
        message = view.emptyMessageLabel
        self.assertIn("Selected: 0", summary.getvar(summary.cget("textvariable")))
        self.assertEqual(message.getvar(message.cget("textvariable")), "No income or expenses.")
        self.assertTrue(message.winfo_ismapped())
        self.assertTrue(view.summarySeparator.winfo_ismapped())
        self.assertEqual(message.winfo_rooty(), summary.winfo_rooty())
        self.assertGreaterEqual(message.winfo_rootx(), summary.winfo_rootx() + summary.winfo_width())
        self.assertFalse(view.messageLabel.winfo_ismapped())
        self.root.geometry("500x400")
        self.root.update()
        view.tabControls.toolbarCanvas.xview_moveto(1)
        self.root.update()
        self.assertLessEqual(message.winfo_rootx() + message.winfo_width(),
                             view.tabControls.toolbarCanvas.winfo_rootx() + view.tabControls.toolbarCanvas.winfo_width() + 1)
        view.setDynamicData([("2024-01", 100, 50)], [], [], {})
        self.root.update()
        self.assertFalse(message.winfo_ismapped())
        self.assertTrue(view.summarySeparator.winfo_ismapped())
        self.assertLess(view.summarySeparator.winfo_rootx(), view.periodSummaryLabel.winfo_rootx())
        self.assertFalse(view.messageLabel.winfo_ismapped())
        view.setDynamicData([], [], [], {}, error="Invalid date")
        self.root.update()
        self.assertFalse(message.winfo_ismapped())
        self.assertTrue(view.messageLabel.winfo_ismapped())
        self.assertFalse(view.summarySeparator.winfo_ismapped())
        self.assertEqual(view.message.get(), "Invalid date")
        view.setDynamicData([], [], [], {}, categoryError="Invalid category")
        self.root.update()
        self.assertTrue(view.messageLabel.winfo_ismapped())
        self.assertEqual(view.message.get(), "Invalid category")
        view.categoriesOption.invoke()
        self.root.update()
        self.assertTrue(message.winfo_ismapped())
        self.assertFalse(view.messageLabel.winfo_ismapped())

    def testTabToolbarRevealsKeyboardFocus(self):
        controls = createTabToolbar(self.root)
        first = ttk.Entry(controls, width=20)
        first.pack(side="left")
        for index in range(4):
            ttk.Button(controls, text=f"Option {index}", width=20).pack(side="left")
        group = ttk.Frame(controls)
        group.pack(side="left")
        last = ttk.Entry(group, width=20)
        last.pack()
        self.root.geometry("350x200")
        self.root.deiconify()
        self.root.update()
        last.focus_force()
        self.root.update()
        canvas = controls.toolbarCanvas
        self.assertGreaterEqual(last.winfo_rootx(), canvas.winfo_rootx())
        self.assertLessEqual(last.winfo_rootx() + last.winfo_width(),
                             canvas.winfo_rootx() + canvas.winfo_width())
        first.focus_force()
        self.root.update()
        self.assertGreaterEqual(first.winfo_rootx(), canvas.winfo_rootx())
        self.assertLessEqual(first.winfo_rootx() + first.winfo_width(),
                             canvas.winfo_rootx() + canvas.winfo_width())
        controls.master.master.destroy()
        self.root.update()

    def testNarrowMainToolbarsKeepControlsAccessible(self):
        saveMovement(self.connection, "2024-01-05", "Gasto", "Shop", "5")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        self.root.geometry("720x440")
        self.root.deiconify()
        self.root.update()
        self.assertGreaterEqual(app.monthlyChart.chart.winfo_height(), 80)
        for frame, controls in (
                (app.listFrame, app.buttons),
                (app.ticketsFrame, app.ticketsView.ticketPicker.master),
                (app.monthlyFrame, app.monthlyTable.groupUnitChoice.master)):
            app.tabs.select(frame)
            self.root.update()
            self.assertFalse(any(isinstance(child, (tk.Canvas, ttk.Scrollbar))
                                 for child in controls.winfo_children()))
            for child in controls.winfo_children():
                if child.winfo_ismapped():
                    self.assertLessEqual(child.winfo_rootx() + child.winfo_reqwidth(),
                                         controls.winfo_rootx() + controls.winfo_width())
        for frame, view in (
                (app.projectsFrame, app.projectBudgets),
                (app.productsFrame, app.productsView),
                (app.suppliersFrame, app.suppliersView)):
            app.tabs.select(frame)
            self.root.update()
            view.summary.set("Large totals: " + "1234567890 " * 15)
            self.root.update()
            controls = view.tabControls
            label = next(child for child in controls.winfo_children()
                         if isinstance(child, ttk.Label) and child.cget("textvariable") == str(view.summary))
            self.assertTrue(controls.toolbarScrollbar.winfo_ismapped())
            controls.toolbarCanvas.xview_moveto(1)
            self.root.update()
            self.assertLessEqual(label.winfo_rootx() + label.winfo_width(),
                                 controls.toolbarCanvas.winfo_rootx() + controls.toolbarCanvas.winfo_width() + 1)
            view.summary.set("Short summary")
            self.root.update()
            self.assertEqual(int(label.cget("wraplength") or 0), 0)
            view.summary.set("Large totals: " + "1234567890 " * 15)
            self.root.update()
            self.root.geometry("1600x600")
            self.root.update()
            self.assertEqual(int(label.cget("wraplength") or 0), 0)
            self.root.geometry("720x440")
            self.root.update()
        app.tabs.select(app.listFrame)
        self.root.update()
        selectAll = next(child for child in app.buttons.winfo_children()
                         if isinstance(child, ttk.Button) and child.cget("text") == "Select all")
        selectAll.invoke()
        self.assertEqual(len(app.table.selection()), 1)

    def testToolbarResizePreservesActiveDateEdit(self):
        app = Application(self.root, self.connection)
        self.root.geometry("1600x600")
        self.root.deiconify()
        self.root.update()
        entry = next(child for child in app.periodControls.winfo_children()
                     if isinstance(child, ttk.Entry))
        entry.focus_force()
        entry.delete(0, "end")
        entry.insert(0, "2024-01-")
        lostFocus = []
        entry.bind("<FocusOut>", lambda event: lostFocus.append(True), add="+")
        self.root.update()
        self.root.geometry("720x600")
        self.root.update()
        self.assertIs(self.root.focus_get(), entry)
        self.assertEqual(entry.get(), "2024-01-")
        self.assertFalse(lostFocus)

    def testToolbarResizeKeepsDateControlsMapped(self):
        app = Application(self.root, self.connection, multiDatabase=True)
        self.root.geometry("1600x600")
        self.root.deiconify()
        self.root.update()
        unmapped = []
        app.periodControls.bind("<Unmap>", lambda event: unmapped.append(event.widget), add="+")
        for width in (720, 1600):
            self.root.geometry(f"{width}x600")
            self.root.update()
            self.assertTrue(app.periodControls.winfo_ismapped())
            if width == 1600: self.assertTrue(app.summaryLabel.winfo_ismapped())
        self.assertFalse(unmapped)

    def testToolbarControlsAreNotCoveredByLayoutRows(self):
        app = Application(self.root, self.connection, multiDatabase=True)
        self.root.geometry("1600x600")
        self.root.deiconify()
        self.root.update()
        entries = [child for child in app.periodControls.winfo_children()
                   if isinstance(child, ttk.Entry)]
        for width in (1600, 720, 1600):
            self.root.geometry(f"{width}x600")
            self.root.update()
            for widget in (*entries, app.summaryLabel):
                if not widget.winfo_ismapped(): continue
                x = widget.winfo_rootx() + widget.winfo_width() // 2
                y = widget.winfo_rooty() + widget.winfo_height() // 2
                self.assertIs(self.root.winfo_containing(x, y), widget)
        allButton = next(child for child in app.periodControls.winfo_children()
                         if isinstance(child, ttk.Button) and child.cget("text") == "All")
        x = allButton.winfo_rootx() + allButton.winfo_width() // 2
        y = allButton.winfo_rooty() + allButton.winfo_height() // 2
        self.assertIs(self.root.winfo_containing(x, y), allButton)
        app.setRecentPeriod(1)
        allButton.event_generate("<ButtonPress-1>", x=allButton.winfo_width() // 2,
                                 y=allButton.winfo_height() // 2)
        allButton.event_generate("<ButtonRelease-1>", x=allButton.winfo_width() // 2,
                                 y=allButton.winfo_height() // 2)
        self.assertEqual(app.period, ("", ""))

    def testMainSummaryHidesValuesWithoutWrapping(self):
        saveMovement(self.connection, "2024-01-05", "Ingreso", "Salary", "123456789,99")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        self.root.geometry("1600x600")
        self.root.deiconify()
        self.root.update()
        self.assertTrue(all(label.winfo_ismapped() for label in
                            (app.summaryLabel, *app.summaryMetricLabels.values())))
        self.assertTrue(app.periodHeader.dateLabel.winfo_ismapped())
        row = app.periodControls.master
        for width in (1300, 1100, 900, 780, 720):
            self.root.geometry(f"{width}x600")
            self.root.update()
            self.assertLessEqual(row.winfo_height(), app.periodControls.winfo_reqheight() + 2)
            for widget in (*app.periodControls.winfo_children(), app.summaryLabel,
                           *app.summaryMetricLabels.values()):
                if not widget.winfo_ismapped(): continue
                self.assertLessEqual(widget.winfo_rootx() + widget.winfo_reqwidth(),
                                     row.winfo_rootx() + row.winfo_width())
                self.assertLess(widget.winfo_rooty(), row.winfo_rooty() + row.winfo_height())
        self.assertFalse(app.summaryLabel.winfo_ismapped())
        self.assertFalse(app.periodHeader.dateLabel.winfo_ismapped())
        self.assertTrue(app.summaryMetricLabels["income"].winfo_ismapped())
        app.table.selection_set(app.table.get_children()[0])
        self.root.update()
        self.assertIn("Selected: 1", app.tableFilter.selectedSummary.get())
        self.root.geometry("1600x600")
        self.root.update()
        self.assertTrue(all(label.winfo_ismapped() for label in
                            (app.summaryLabel, *app.summaryMetricLabels.values())))
        self.assertIn("Selected: 1", app.tableFilter.compactSummary.get())
        self.assertTrue(app.periodHeader.dateLabel.winfo_ismapped())

    def testMainSummaryReactsToChangingTextWithoutResize(self):
        app = Application(self.root, self.connection)
        self.root.geometry("1400x600")
        self.root.deiconify()
        self.root.update()
        originalRange = app.databaseDateRange.get()
        app.databaseDateRange.set("Database: " + "9" * 100)
        self.root.update()
        self.assertFalse(app.periodHeader.dateLabel.winfo_ismapped())
        app.databaseDateRange.set(originalRange)
        self.root.update()
        self.assertTrue(app.periodHeader.dateLabel.winfo_ismapped())

    def testToolbarReflowPreservesTableEditor(self):
        view = ProductsView(self.root, self.connection, lambda: None)
        view.pack(fill="both", expand=True)
        self.root.geometry("1600x400")
        self.root.deiconify()
        self.root.update()
        view.startEdit("__new", "concept")
        editor = view.editor
        editor.insert(0, "Draft product")
        editor.focus_force()
        view.summary.set("A long summary " * 20)
        self.root.geometry("720x400")
        self.root.update()
        self.assertIs(view.editor, editor)
        self.assertIs(self.root.focus_get(), editor)
        self.assertEqual(editor.get(), "Draft product")
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM products").fetchone()[0], 0)
        view.cancelEdit()

    def testImportControlsFitNarrowWindow(self):
        view = SheetView(self.root, lambda: self.connection, lambda: None)
        view.sheetFile.set("Long path " * 30)
        view.window.geometry("720x600")
        self.root.update()
        controls = view.tabs.master.master
        mapping = view.fields["date"].master.master
        for field in (view.tabs, *view.fields.values()):
            toolbar = controls if field is view.tabs else mapping
            self.assertTrue(field.winfo_ismapped())
            self.assertLessEqual(field.winfo_rootx() + field.winfo_reqwidth(),
                                 toolbar.winfo_rootx() + toolbar.winfo_width())
        sheetControls = controls.master.winfo_children()[0]
        label = next(child for child in sheetControls.winfo_children() if isinstance(child, ttk.Label))
        self.assertLessEqual(label.winfo_rootx() + label.winfo_reqwidth(),
                             sheetControls.winfo_rootx() + sheetControls.winfo_width())
        view.window.destroy()

    def testDynamicFollowsExpenseLegendOrder(self):
        for day, description, amount in (
                ("2024-01-05", "Main", "100"),
                ("2024-01-06", "Second", "10"),
                ("2024-01-07", "Tiny", "1"),
                ("2024-01-08", "Unknown", "2")):
            saveMovement(self.connection, day, "Gasto", description, amount)
        with self.connection:
            self.connection.executemany("INSERT INTO concepts (name) VALUES (?)",
                                        [("Alpha",), ("Beta",), ("Zulu",)])
            self.connection.executemany(
                "UPDATE concept_categories SET category = ? WHERE description = ?",
                [("Alpha", "Main"), ("Zulu", "Second"), ("Beta", "Tiny")])
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        chart = app.expenseCategoryChart
        view = app.monthlyTable
        table = view.table
        self.assertEqual(chart.legendCategories(), ["Alpha", "Zulu", "Beta", "Other (small)", None])
        self.assertEqual(view.categories, ["Alpha", "Zulu", "Beta", None])
        self.assertEqual([table.heading(column, "text").split(" ▾")[0] for column in table["columns"]],
                         ["Month", "Profit", "Income", "Expenses", "Alpha", "Zulu", "Beta", "Uncategorized"])
        app.selectMonthlyMonth("2024-01")
        self.assertEqual(view.categories, ["Alpha", "Zulu", "Beta", None])
        self.assertEqual(view.categoryRows["2024-01"]["Zulu"], 1000)
        view.monthsInRowsOption.invoke()
        self.assertEqual([table.set(item, "item") for item in table.get_children()][-4:],
                         ["Alpha", "Zulu", "Beta", "Uncategorized"])
        chart.groupSmallOption.invoke()
        chart.fixedCategoryOrder.set(False)
        chart.updateChart()
        self.assertEqual(view.categories, ["Alpha", "Zulu", "Beta", None])
        self.assertEqual([table.set(item, "item") for item in table.get_children()][-4:],
                         ["Alpha", "Zulu", "Beta", "Uncategorized"])
        zulu = next(item for item in table.get_children() if table.set(item, "item") == "Zulu")
        with patch.object(table, "identify_region", return_value="cell"), patch.object(
                table, "identify_row", return_value=zulu), patch.object(
                    table, "identify_column", return_value="#1"):
            view.selectCategoryCell(SimpleNamespace(x=1, y=1))
        self.assertEqual([app.table.set(item, "description") for item in app.table.get_children()], ["Second"])
        chart.fixedCategoryOrder.set(True)
        chart.updateChart()
        self.assertEqual(view.categories, ["Alpha", "Zulu", "Beta", None])

    def testDynamicGroupsSelectedMonthsAndAllRestoresPeriod(self):
        for day, description, amount in (
                ("2024-01-05", "Shop", "5"),
                ("2024-02-05", "Shop", "7"),
                ("2024-03-05", "Shop", "3"),
                ("2024-04-05", "Shop", "2")):
            saveMovement(self.connection, day, "Gasto", description, amount)
        with self.connection:
            self.connection.execute("INSERT INTO concepts (name) VALUES ('Food')")
            self.connection.execute("UPDATE concept_categories SET category = 'Food' WHERE description = 'Shop'")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        self.assertIn("Monthly", [app.tabs.tab(tab, "text") for tab in app.tabs.tabs()])
        self.assertNotIn("Dynamic", [app.tabs.tab(tab, "text") for tab in app.tabs.tabs()])
        self.assertNotIn("MonthlySelected", [app.tabs.tab(tab, "text") for tab in app.tabs.tabs()])
        self.assertEqual(app.monthlyTable.groupCount, 1)
        app.selectMonthlyMonth("2024-01")
        app.toggleMonthlyMonth("2024-03")
        app.monthlyTable.groupCountText.set("3")
        app.monthlyTable.applyGrouping()
        self.assertEqual(app.monthlyTable.rows, [("2024-01 - 2024-03", 0, 800)])
        self.assertEqual(app.monthlyTable.categoryRows["2024-01 - 2024-03"]["Food"], 800)
        self.assertIn("Expenses: 8,00 €", app.monthlyTable.periodSummary.get())
        table = app.monthlyTable.table
        item = next(item for item in table.get_children()
                    if table.set(item, "month") == "2024-01 - 2024-03")
        with patch.object(table, "identify_region", return_value="cell"), patch.object(
                table, "identify_row", return_value=item), patch.object(
                    table, "identify_column", return_value="#4"):
            app.monthlyTable.selectCategoryCell(SimpleNamespace(x=1, y=1))
        self.assertEqual({app.table.set(item, "date") for item in app.table.get_children()},
                         {"2024-01-05", "2024-03-05"})
        app.monthlyTable.selectAllButton.invoke()
        self.assertEqual(set(table.selection()), set(table.get_children()))
        app.monthlyTable.allMonthsButton.invoke()
        self.assertEqual(app.selectedMonths, set())
        self.assertEqual(app.tabs.select(), str(app.monthlyFrame))
        self.assertEqual(app.monthlyTable.rows, [
            ("2024-01 - 2024-03", 0, 1500), ("2024-04 - 2024-06", 0, 200)])
        self.assertIn("Expenses: 17,00 €", app.monthlyTable.periodSummary.get())
        with patch("showMonthlySummary.messagebox.showerror") as error:
            app.monthlyTable.groupCountText.set("0")
            app.monthlyTable.applyGrouping()
            error.assert_called_once()
        self.assertEqual(app.monthlyTable.groupCount, 3)
        self.assertEqual(app.monthlyTable.groupCountText.get(), "3")

    def testBudgetTableShowsTypeAndLatestMonthsInitially(self):
        for month in ("2024-01", "2024-02", "2024-03", "2024-04"):
            saveMovement(
                self.connection, f"{month}-05",
                "Gasto", "Shop", "1")
        with self.connection:
            self.connection.execute(
                "INSERT INTO concepts (name, categoryType) "
                "VALUES ('Food', 'Fix')")
            self.connection.execute(
                "UPDATE concept_categories SET category = 'Food' "
                "WHERE description = 'Shop'")
            period = self.connection.execute(
                "SELECT id FROM category_budget_periods").fetchone()[0]
            self.connection.execute(
                "INSERT INTO category_budgets "
                "(category, budgetPeriodId, cents) "
                "VALUES ('Food', ?, 218000)",
                (period,))
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        self.assertEqual(
            app.availableConcepts["columns"][:2],
            ("name", "type"))
        self.assertEqual(
            [column for column in app.availableConcepts["columns"]
             if column.startswith("spent")],
            ["spent202404", "spent202403", "spent202402"])
        category = next(
            item for item in app.availableConcepts.get_children()
            if app.availableConcepts.set(item, "name") == "Food")
        self.assertEqual(
            app.availableConcepts.set(category, f"budget{period}"),
            "2180,00 €")
        self.assertEqual(
            app.availableConcepts.set(category, "spent202404"),
            "1,00 €")
        self.assertEqual(
            app.availableConcepts.set(category, "type"), "Fix")

    def testDynamicGroupsDaysAndCategoriesWithScopedDetails(self):
        for day, description, amount in (
                ("2024-01-29", "Shop", "5"),
                ("2024-01-31", "Shop", "2"),
                ("2024-02-01", "Shop", "7"),
                ("2024-02-05", "Other", "3")):
            saveMovement(self.connection, day, "Gasto", description, amount)
        with self.connection:
            self.connection.execute("INSERT INTO concepts (name) VALUES ('Food')")
            self.connection.execute("UPDATE concept_categories SET category = 'Food' WHERE description = 'Shop'")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        app.monthlyTable.groupUnit.set("Days")
        app.monthlyTable.groupCountText.set("7")
        app.monthlyTable.applyGrouping()
        self.assertEqual(app.monthlyTable.rows, [
            ("2024-01-29 - 2024-02-04", 0, 1400),
            ("2024-02-05 - 2024-02-11", 0, 300)])
        self.assertEqual(app.monthlyTable.categoryRows["2024-01-29 - 2024-02-04"]["Food"], 1400)
        app.selectMonthlyMonth("2024-01")
        self.assertEqual(app.monthlyTable.rows, [("2024-01-29 - 2024-02-04", 0, 700)])
        app.selectTableCategoryMovements("2024-01-29 - 2024-02-04", "Food", {"Food"})
        self.assertEqual({app.table.set(item, "date") for item in app.table.get_children()},
                         {"2024-01-29", "2024-01-31"})
        app.selectAllMonthlyMonths()
        app.selectTableCategoryMovements("2024-01-29 - 2024-02-04", "Food", {"Food"})
        self.assertEqual({app.table.set(item, "date") for item in app.table.get_children()},
                         {"2024-01-29", "2024-01-31", "2024-02-01"})

    def testDynamicUncategorizedCellOpensGroupedMovements(self):
        saveMovement(self.connection, "2024-01-01", "Gasto", "Unknown", "5")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        table = app.monthlyTable.table
        item = table.get_children()[0]
        with patch.object(table, "identify_region", return_value="cell"), patch.object(
                table, "identify_row", return_value=item), patch.object(
                    table, "identify_column", return_value="#4"):
            app.monthlyTable.selectCategoryCell(SimpleNamespace(x=1, y=1))
        self.assertEqual([app.table.set(row, "description") for row in app.table.get_children()], ["Unknown"])

    def testDynamicAlwaysGroupsByCategoryWithoutConceptSelector(self):
        saveMovement(self.connection, "2024-01-01", "Gasto", "Shop East", "4")
        saveMovement(self.connection, "2024-02-01", "Gasto", "Shop West", "6")
        with self.connection:
            self.connection.execute(
                "INSERT INTO concept_reduction_rules (pattern, replacement) VALUES ('shop', 'Shops')")
            self.connection.execute("INSERT INTO concepts (name) VALUES ('Food')")
            self.connection.execute(
                "UPDATE concept_categories SET category = 'Food' WHERE description IN ('Shop East', 'Shop West')")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        app.activeReducedConcepts = True
        options = app.monthlyTable.groupUnitChoice.master
        choices = [widget for widget in options.winfo_children() if isinstance(widget, ttk.Combobox)]
        self.assertEqual(choices, [app.monthlyTable.groupUnitChoice])
        app.monthlyTable.groupCountText.set("3")
        app.monthlyTable.applyGrouping()
        self.assertEqual(app.monthlyTable.categoryRows["2024-01 - 2024-03"], {"Food": 1000})
        app.selectTableCategoryMovements("2024-01 - 2024-03", "Food", {"Food"})
        self.assertEqual({app.table.set(row, "description") for row in app.table.get_children()},
                         {"Shop East", "Shop West"})

    def testDynamicDayBucketsRespectSelectedDateRange(self):
        for day in ("2024-01-01", "2024-01-05", "2024-01-11", "2024-01-12"):
            saveMovement(self.connection, day, "Gasto", "Shop", "1")
        app = Application(self.root, self.connection)
        app.periodStart.set("2024-01-04")
        app.periodEnd.set("2024-01-11")
        app.applyPeriod()
        app.monthlyTable.groupUnit.set("Days")
        app.monthlyTable.groupCountText.set("7")
        app.monthlyTable.applyGrouping()
        self.assertEqual(app.monthlyTable.rows, [
            ("2024-01-04 - 2024-01-10", 0, 100),
            ("2024-01-11 - 2024-01-17", 0, 100)])
        app.selectTableCategoryMovements("2024-01-11 - 2024-01-17", "Uncategorized", {None})
        self.assertEqual([app.table.set(row, "date") for row in app.table.get_children()], ["2024-01-11"])

    def testDatePresetsUseFullMonths(self):
        app = Application(self.root, self.connection)
        with patch("Expenses.date", wraps=date) as clock:
            clock.today.return_value = date(2024, 5, 17)
            app.setRecentPeriod(3)
        self.assertEqual(app.period, ("2024-03-01", "2024-05-31"))

    def testDateOrderSettingPersistsAndUpdatesViews(self):
        for day in ("2024-01-01", "2024-02-01"):
            saveMovement(self.connection, day, "Gasto", day, "1")
        with tempfile.TemporaryDirectory() as folder, patch.object(rememberDatabase, "settingsPath", Path(folder) / "activeDatabase.txt"):
            app = Application(self.root, self.connection)
            app.setRecentPeriod(0)
            self.assertTrue(app.activeDateDescending)
            self.assertEqual([app.table.set(item, "date") for item in app.table.get_children()], ["2024-02-01", "2024-01-01"])
            self.assertEqual([row[0] for row in app.monthlyChart.rows], ["2024-02", "2024-01"])
            self.assertEqual(app.monthlyTable.table.item(app.monthlyTable.table.get_children()[0], "values")[0], "2024-02")
            app.dateDescending.set(False)
            app.changeDateOrder()
            self.assertEqual(self.connection.execute(
                "SELECT value FROM app_settings WHERE key = 'view_dateDescending'").fetchone()[0], "false")
            self.assertEqual([app.table.set(item, "date") for item in app.table.get_children()], ["2024-01-01", "2024-02-01"])
            self.assertEqual([row[0] for row in app.monthlyChart.rows], ["2024-01", "2024-02"])
            self.assertEqual([row[0] for row in app.expenseCategoryChart.rows], ["2024-01", "2024-02"])
            self.assertEqual(app.monthlyTable.table.item(app.monthlyTable.table.get_children()[0], "values")[0], "2024-01")
            app.dateDescending.set(True)
            with patch.object(app.viewSettings, "saveMany", return_value=False):
                app.changeDateOrder()
            self.assertFalse(app.dateDescending.get())
            view = GenericView(self.root, lambda: self.connection, lambda: None, dateDescending=False)
            view.showRows([["Date", "Description", "Amount"], ["2024-02-01", "Later", "1"],
                           ["invalid", "Unknown", "1"], ["2024-01-01", "Earlier", "1"]], 0)
            self.assertEqual([view.table.set(item, "0") for item in view.table.get_children()],
                             ["2024-01-01", "2024-02-01", "invalid"])
            view.tableFilter.sort("0", True)
            self.assertEqual([view.table.set(item, "0") for item in view.table.get_children()],
                             ["2024-02-01", "2024-01-01", "invalid"])
            view.window.destroy()

    def testMonthlyFixedColumnAndMonthSort(self):
        view = MonthlyTotalsTable(self.root)
        view.monthDescending = False
        view.pack(fill="both", expand=True)
        rows = [(f"{2023 + index // 12}-{index % 12 + 1:02d}", 10000, index * 100) for index in range(24)]
        view.setRows(rows)
        view.setCategories([], ["Food", "Housing", "Other"])
        self.root.geometry("600x250")
        self.root.deiconify()
        self.root.update()
        fixed = view.fixedColumn
        self.assertEqual(fixed.item(fixed.get_children()[0], "values"), ("2023-01",))
        position = fixed.winfo_rootx()
        first = fixed.get_children()[0]
        x, y, width, height = fixed.bbox(first, "fixed")
        view.selectRow(Mock(x=x + width // 2, y=y + height // 2))
        self.assertEqual(fixed.selection(), (first,))
        self.assertEqual(view.table.selection(), (first,))
        self.assertIn("Selected: 1  |  Excluded: 1  |  Sum: 200,00 €",
                      view.tableFilter.selectionSummary.get())
        third = fixed.get_children()[2]
        x, y, width, height = fixed.bbox(third, "fixed")
        view.selectRow(Mock(x=x + width // 2, y=y + height // 2, state=1))
        self.assertEqual(view.table.selection(), tuple(fixed.get_children()[:3]))
        self.assertIn("Selected: 3  |  Excluded: 3  |  Sum: 600,00 €",
                      view.tableFilter.selectionSummary.get())
        view.table.xview_moveto(1)
        self.root.update()
        self.assertEqual(view.table.xview()[0], 0)
        self.assertEqual(fixed.winfo_rootx(), position)
        view.table.yview_moveto(1)
        self.root.update()
        self.assertAlmostEqual(fixed.yview()[0], view.table.yview()[0], places=2)
        def click(time):
            fixed.event_generate("<ButtonPress-1>", x=10, y=10, time=time)
            fixed.event_generate("<ButtonRelease-1>", x=10, y=10, time=time + 10)
            self.root.update()
        with patch("filterTable.ColumnFilter") as opened:
            click(1000)
            click(1100)
            opened.assert_called_once_with(view.tableFilter, "month")
        self.assertEqual(fixed.item(fixed.get_children()[0], "values"), ("2023-01",))
        click(2000)
        self.root.after(400, self.root.quit)
        self.root.mainloop()
        self.assertEqual(fixed.item(fixed.get_children()[0], "values"), ("2024-12",))
        self.assertEqual(view.table.item(view.table.get_children()[0], "values")[0], "2024-12")
        view.monthsInRowsOption.invoke()
        self.assertEqual(view.table.heading("month0", "text").split(" ▾")[0], "2024-12")
        self.assertEqual(fixed.item(fixed.get_children()[0], "values"), ("Profit",))
        view.monthsInRowsOption.invoke()
        click(3000)
        self.root.after(400, self.root.quit)
        self.root.mainloop()
        self.assertEqual(fixed.item(fixed.get_children()[0], "values"), ("2023-01",))
        view.destroy()

    def testMonthlyAutoFitThreshold(self):
        view = MonthlyTotalsTable(self.root)
        view.setRows([(f"2024-{month:02d}", 10000, 100) for month in range(1, 5)])
        self.assertFalse(view.tableFilter.autoFitToWindow)
        view.setRows([(f"2024-{month:02d}", 10000, 100) for month in range(1, 6)])
        self.assertTrue(view.tableFilter.autoFitToWindow)
        view.monthsInRowsOption.invoke()
        self.assertTrue(view.tableFilter.autoFitToWindow)
        view.setRows([("2024-01", 10000, 100)])
        view.setCategories([("2024-01", {})], ["A", "B", "C", "D", "E"])
        self.assertTrue(view.tableFilter.autoFitToWindow)
        view.destroy()

    def testTableVisualizationSettings(self):
        saveMovement(self.connection, "2024-01-01", "Gasto", "Coffee", "1")
        saveMovement(self.connection, "2024-01-02", "Gasto", "Coffee", "2")
        self.connection.execute("INSERT INTO concepts (name, color) VALUES ('Food', '#2468ac')")
        self.connection.execute("UPDATE concept_categories SET category = 'Food' WHERE description = 'Coffee'")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        item = "1"
        self.assertTrue(app.tableCategoryText.get())
        app.tableCategoryText.set(False)
        app.changeTableVisualization()
        app.tableCategoryText.set(True)
        app.changeTableVisualization()
        tag = next(tag for tag in app.table.item(item, "tags") if tag.startswith("__category_row_"))
        self.assertEqual(str(app.table.tag_configure(tag, "foreground")), "#2468ac")
        app.tableCategoryCells.set(True)
        app.changeTableVisualization()
        tag = next(tag for tag in app.table.item(item, "tags") if tag.startswith("__category_row_"))
        self.assertEqual(str(app.table.tag_configure(tag, "background")), "#2468ac")
        self.assertEqual(str(app.table.tag_configure(tag, "foreground")), "white")
        app.tableAlternateRows.set(False)
        app.tableBorders.set(False)
        app.tableAutoFitColumns.set("off")
        app.changeTableVisualization()
        app.applyCategoryRowColors()
        self.assertTrue(
            any(tag.startswith("__stripe")
                for tag in app.table.item(
                    app.table.get_children()[1], "tags")))
        stored = dict(self.connection.execute(
            "SELECT substr(key, 14), value FROM app_settings WHERE key LIKE 'table_visual_%'"))
        self.assertEqual(stored, {
            "alternateRows": "1", "categoryText": "1", "categoryCells": "1",
            "borders": "0", "autoFitColumns": "off",
        })

    def testViewSettingsPersistWhenReopeningDatabase(self):
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "views.sqlite3")
            connection = openDatabase(path)
            saveMovement(connection, "2024-01-01", "Gasto", "Coffee", "1")
            with connection:
                connection.execute(
                    "INSERT INTO movements (date, type, description, cents) "
                    "VALUES ('2020-01-01', 'Ajuste de saldo', 'Balance', 100)")
            window = tk.Toplevel(self.root)
            app = Application(window, connection)
            projectId = saveProject(connection, "Garden")
            app.openProjectMaterial(projectId, activate=False)
            materials = app.projectMaterialTabs[projectId][1]
            materials.orderChoice.set("OrderByStatus")
            materials.changeOrder()
            self.assertEqual(connection.execute(
                "SELECT value FROM app_settings WHERE key = ?",
                (f"view_materials{projectId}Order",)).fetchone()[0], '"ByStatus"')
            app.dateDescending.set(False)
            app.changeDateOrder()
            app.expenseCategoryChart.mode.set("columns")
            app.expenseCategoryChart.fixedCategoryOrder.set(False)
            app.expenseCategoryChart.groupSmall.set(False)
            app.expenseCategoryChart.smallPercentageText.set("4,5")
            app.expenseCategoryChart.applySmallPercentage()
            app.expenseCategoryChart.axisMaximumText.set("500")
            app.expenseCategoryChart.applyAxisMaximum()
            app.projectChart.stacked.set(False)
            app.projectChart.compactX.set(True)
            app.projectChart.groupSmall.set(False)
            app.projectChart.groupPercentage.set("7.5")
            app.projectChart.showFinished.set(True)
            app.catalogCharts["Products"].stacked.set(True)
            app.catalogCharts["Products"].smallPercentageText.set("8")
            app.catalogCharts["Products"].applySmallPercentage()
            app.monthlyTable.showCategories.set(False)
            app.monthlyTable.monthsInRows.set(False)
            app.monthlyTable.groupCountText.set("3")
            app.monthlyTable.groupUnit.set("Days")
            app.monthlyTable.applyGrouping()
            app.showAccepted.set(True)
            app.reducedConcepts.set(False)
            app.changeConceptMode()
            app.periodStart.set("2024-01-01")
            app.periodEnd.set("2024-12-31")
            app.applyPeriod()
            app.tableFilter.sort("description", False)
            app.tableFilter.text.set("Coffee")
            app.tableFilter.setColumnFilter("type", {"Gasto"})
            app.monthlyTable.tableFilter.sort("item", True)
            app.monthlyTable.tableFilter.setColumnFilter("item", {"Expenses"})
            selectColumns(app.tableFilter)
            selector = next(child for child in app.table.winfo_children() if isinstance(child, tk.Toplevel))
            frame = selector.winfo_children()[0]
            choices = next(child for child in frame.winfo_children() if isinstance(child, ttk.Frame)).winfo_children()[0]
            choices.selection_clear(0, "end")
            choices.selection_set(0)
            choices.selection_set(2)
            frame.winfo_children()[-1].winfo_children()[0].invoke()
            self.assertEqual(app.table["displaycolumns"], ("date", "description"))
            with connection:
                connection.execute(
                    "UPDATE movements SET date = '2020-01-01' WHERE type = 'Ajuste de saldo'")
            window.destroy()
            connection.close()

            connection = openDatabase(path)
            window = tk.Toplevel(self.root)
            app = Application(window, connection)
            self.assertFalse(app.activeDateDescending)
            self.assertEqual(app.expenseCategoryChart.mode.get(), "columns")
            self.assertFalse(app.expenseCategoryChart.fixedCategoryOrder.get())
            self.assertFalse(app.expenseCategoryChart.groupSmall.get())
            self.assertEqual(app.expenseCategoryChart.smallPercentage, Decimal("4.5"))
            self.assertEqual(app.expenseCategoryChart.axisMaximumOverride, 50000)
            self.assertFalse(app.projectChart.stacked.get())
            self.assertTrue(app.projectChart.compactX.get())
            self.assertFalse(app.projectChart.groupSmall.get())
            self.assertEqual(app.projectChart.groupPercentage.get(), "7.5")
            self.assertTrue(app.projectChart.showFinished.get())
            self.assertTrue(app.catalogCharts["Products"].stacked.get())
            self.assertFalse(app.catalogCharts["Tickets"].stacked.get())
            self.assertEqual(app.catalogCharts["Products"].smallPercentage, Decimal("8"))
            self.assertFalse(app.monthlyTable.showCategories.get())
            self.assertFalse(app.monthlyTable.monthsInRows.get())
            self.assertEqual((app.monthlyTable.groupCount, app.monthlyTable.appliedGroupUnit), (3, "Days"))
            self.assertEqual(app.monthlyTable.tableFilter.sortColumn, "item")
            self.assertEqual(app.monthlyTable.tableFilter.columnFilters["item"], ({"Expenses"}, None, None))
            self.assertTrue(app.showAccepted.get())
            self.assertFalse(app.activeReducedConcepts)
            self.assertEqual(app.period, ("2024-01-01", "2024-12-31"))
            self.assertEqual(app.tableFilter.sortColumn, "description")
            self.assertEqual(app.tableFilter.text.get(), "Coffee")
            self.assertEqual(app.tableFilter.columnFilters["type"], ({"Gasto"}, None, None))
            self.assertEqual(app.table["displaycolumns"], ("date", "description"))
            self.assertEqual(app.projectMaterialTabs[projectId][1].orderChoice.get(), "OrderByStatus")
            self.assertEqual(connection.execute(
                "SELECT date FROM movements WHERE type = 'Ajuste de saldo'").fetchone()[0], "2020-01-01")
            window.destroy()
            connection.close()

    def testViewSettingsAreIsolatedAndInvalidEditsAreNotSaved(self):
        firstWindow = tk.Toplevel(self.root)
        first = Application(firstWindow, self.connection)
        secondConnection = openDatabase(":memory:")
        secondWindow = tk.Toplevel(self.root)
        second = Application(secondWindow, secondConnection)
        first.tableBorders.set(False)
        first.changeTableVisualization()
        second.tableBorders.set(True)
        second.changeTableVisualization()
        from filterTable import getTableVisualization
        self.assertFalse(getTableVisualization(first.table)["borders"])
        self.assertTrue(getTableVisualization(second.table)["borders"])
        first.projectChart.stacked.set(False)
        self.assertTrue(second.projectChart.stacked.get())
        first.expenseCategoryChart.smallPercentageText.set("bad")
        first.expenseCategoryChart.applySmallPercentage()
        self.assertIsNone(self.connection.execute(
            "SELECT value FROM app_settings WHERE key = 'view_expensePercentage'").fetchone())
        first.expenseCategoryChart.axisMaximumText.set("500")
        first.expenseCategoryChart.applyAxisMaximum()
        first.expenseCategoryChart.axisMaximumText.set("invalid")
        first.expenseCategoryChart.applyAxisMaximum()
        self.assertEqual(first.expenseCategoryChart.axisMaximumOverride, 50000)
        self.assertEqual(self.connection.execute(
            "SELECT value FROM app_settings WHERE key = 'view_expenseAxisMaximum'").fetchone()[0], "50000")
        with patch.object(first.viewSettings, "save", return_value=False):
            first.projectChart.stacked.set(True)
        self.assertFalse(first.projectChart.stacked.get())
        with self.connection:
            self.connection.execute(
                "INSERT INTO app_settings (key, value) VALUES ('view_expensePercentage', '\"NaN\"')")
        with patch("tkinter.messagebox.showwarning") as warning:
            first.viewSettings.load()
        warning.assert_called_once()
        self.assertEqual(first.expenseCategoryChart.smallPercentage, Decimal("3"))
        firstWindow.destroy()
        secondWindow.destroy()
        secondConnection.close()

    def testViewSettingsResetOnConnectionChange(self):
        from manageDatabaseFiles import activateDatabase
        firstConnection = openDatabase(":memory:")
        window = tk.Toplevel(self.root)
        app = Application(window, firstConnection)
        app.projectChart.stacked.set(False)
        app.catalogCharts["Products"].groupSmall.set(True)
        app.dateDescending.set(False)
        app.changeDateOrder()
        secondConnection = openDatabase(":memory:")
        activateDatabase(app, secondConnection, True)
        self.assertTrue(app.projectChart.stacked.get())
        self.assertFalse(app.catalogCharts["Products"].groupSmall.get())
        self.assertTrue(app.activeDateDescending)
        self.assertIs(app.catalogCharts["Products"].connection, secondConnection)
        window.destroy()
        secondConnection.close()

    def testPeriodSettingFailureRollsBackBalanceDate(self):
        with self.connection:
            self.connection.execute(
                "INSERT INTO movements (date, type, description, cents) "
                "VALUES ('2020-01-01', 'Ajuste de saldo', 'Balance', 100)")
        app = Application(self.root, self.connection)
        originalPeriod = app.period
        with self.connection:
            self.connection.execute(
                "CREATE TRIGGER reject_period BEFORE INSERT ON app_settings "
                "WHEN NEW.key = 'view_period' BEGIN SELECT RAISE(ABORT, 'read-only'); END")
        app.periodStart.set("2024-01-01")
        app.periodEnd.set("2024-12-31")
        self.assertFalse(app.applyPeriod())
        self.assertEqual(app.period, originalPeriod)
        self.assertEqual(self.connection.execute(
            "SELECT date FROM movements WHERE type = 'Ajuste de saldo'").fetchone()[0], "2020-01-01")

    def testDeletingProjectRemovesItsViewSettings(self):
        projectId = saveProject(self.connection, "Garden")
        app = Application(self.root, self.connection)
        app.openProjectMaterial(projectId, activate=False)
        view = app.projectMaterialTabs[projectId][1]
        view.orderChoice.set("OrderByStatus")
        view.changeOrder()
        deleteProject(self.connection, projectId)
        replacement = saveProject(self.connection, "New")
        self.assertEqual(replacement, projectId)
        self.assertIsNone(self.connection.execute(
            "SELECT value FROM app_settings WHERE key = ?", (f"view_materials{projectId}Order",)).fetchone())

    def testViewChangesDoNotConsumeUndoOrRestoreOldPreferences(self):
        app = Application(self.root, self.connection)
        saveMovement(self.connection, "2024-01-01", "Gasto", "Coffee", "1")
        app.refresh()
        count = len(app.editUndoSnapshots)
        app.projectChart.stacked.set(False)
        app.refresh()
        self.assertEqual(len(app.editUndoSnapshots), count)
        self.assertTrue(app.undoEdit())
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM movements").fetchone()[0], 0)
        self.assertFalse(app.projectChart.stacked.get())
        self.assertTrue(app.redoEdit())
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM movements").fetchone()[0], 1)
        self.assertFalse(app.projectChart.stacked.get())

    def testCustomMonthStartsOnConfiguredDay(self):
        movements = [
            (1, "2026-01-25", "Gasto", "Before", 100, ""),
            (2, "2026-01-26", "Gasto", "Start", 200, ""),
            (3, "2026-02-25", "Gasto", "End", 300, ""),
            (4, "2026-02-26", "Gasto", "Next", 400, "")]
        self.assertEqual(
            monthlyTotals(movements, startDay=26),
            [("2026-01", 0, 100),
             ("2026-02", 0, 500),
             ("2026-03", 0, 400)])
        app = Application(self.root, self.connection)
        with patch(
                "Expenses.simpledialog.askinteger",
                return_value=26):
            app.editMonthStartDay()
        self.assertEqual(app.monthStartDay, 26)
        self.assertEqual(
            self.connection.execute(
                "SELECT value FROM app_settings "
                "WHERE key = 'month_start_day'").fetchone(),
            ("26",))

    def testMonthlySupercategoriesUseIdealPercentages(self):
        saveMovement(
            self.connection, "2026-01-01",
            "Ingreso", "Income", "100")
        for description, amount, category, categoryType in (
                ("Rent", "60", "Rent", "Fix"),
                ("Food", "20", "Food", "Variable"),
                ("Invest", "10", "Invest", "Saved")):
            saveMovement(
                self.connection, "2026-01-10",
                "Gasto", description, amount)
            self.connection.execute(
                "INSERT INTO concepts (name, categoryType) "
                "VALUES (?, ?)", (category, categoryType))
            self.connection.execute(
                "UPDATE concept_categories SET category = ? "
                "WHERE description = ?",
                (category, description))
        self.connection.commit()
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        row = next(iter(app.monthlyTable.rowKinds))
        columns = {
            category: column
            for column, category
            in app.monthlyTable.columnKinds.items()}
        self.assertEqual(
            app.monthlyTable.table.heading(
                columns["Fix"], "text").split(" ▾")[0],
            "Fix (50%)")
        self.assertEqual(
            app.monthlyTable.table.set(
                row, columns["Fix"]),
            "60%")
        self.assertEqual(
            app.monthlyTable.table.set(
                row, columns["Saved"]),
            "20%")
        with patch.object(
                app.monthlyTable, "winfo_screenwidth",
                return_value=1920):
            app.monthlyTable.render()
        self.assertEqual(
            app.monthlyTable.table.set(
                row, columns["Fix"]), "60% (60 €)")
        app.tabs.select(app.monthlyFrame)
        self.root.deiconify()
        self.root.update()
        app.monthlyTable.budgetHighlights.draw()
        self.assertEqual(
            app.monthlyTable.budgetCellDetails(
                row, columns["Fix"]),
            (6000, 5000))
        self.assertTrue(
            app.monthlyTable.budgetHighlights.cells[
                (row, columns["Fix"])].winfo_ismapped())
        chart = app.expenseCategoryChart
        chart.supercategoryMode.set(True)
        chart.showBudget.set(True)
        with patch.object(
                app.monthlyTable, "render") as renderMonthly:
            chart.changeCategoryMode()
        renderMonthly.assert_not_called()
        app.updateMonthlyDetail()
        self.assertTrue({
            "Rent", "Food", "Invest"
        }.issubset({
            value for value
            in app.monthlyTable.columnKinds.values()}))
        values = dict(chart.displayRows)["2026-01"]
        self.assertEqual(values["Fix"], 60)
        self.assertEqual(
            chart.categoryBudget("2026-01", "Fix"), 50)
        self.assertEqual(
            chart.monthTooltipText("2026-01"),
            "2026-01\nFix: 60% (60 €)"
            "\nVariable: 20% (20 €)"
            "\nSaved: 20% (20 €)"
            "\nIncome: 100,00 €"
            "\nExpenses: 80,00 €"
            "\nSaved: 20,00 €")
        chart.rows = [
            ("2026-02", {"Rent": 12000})]
        chart.monthIncome["2026-02"] = 10000
        chart.updateChart()
        self.assertEqual(
            dict(chart.displayRows)["2026-02"],
            {"Fix": 120.0, "Variable": 0.0, "Saved": -20.0})
        self.assertEqual(
            sum(dict(chart.displayRows)["2026-02"].values()), 100)
        chart.axisMinimumText.set("-10")
        chart.applyAxisMinimum()
        self.assertEqual(chart.axisMinimumOverride, -10)
        with patch.object(
                app.monthlyTable, "winfo_screenwidth",
                return_value=1366):
            app.monthlyTable.render()
        narrowRow = next(
            iter(app.monthlyTable.rowKinds))
        self.assertEqual(
            app.monthlyTable.table.set(
                narrowRow, columns["Fix"]), "60%")
        with patch.object(
                chart, "winfo_screenwidth",
                return_value=1366):
            self.assertEqual(
                chart.chartAmountText(
                    100, "2026-02", "Fix"), "100%")

    def testCurrentMonthUsesCompletedIncomeAverage(self):
        rows = [
            ("2026-10", 10000, 4000),
            ("2026-11", 14000, 5000),
            ("2026-12", 7000, 23000)]
        incomeByMonth = fullMonthIncomeByMonth(
            rows, today=date(2026, 12, 8))
        self.assertEqual(incomeByMonth, {
            "2026-10": 10000,
            "2026-11": 14000,
            "2026-12": 12000})
        self.assertIsInstance(incomeByMonth["2026-12"], int)
        self.assertEqual(formatAmount(incomeByMonth["2026-12"]), "120,00 €")

    def testMonthlySummaryEmptyAndInvalidDates(self):
        self.assertEqual(monthlyTotals([]), [])
        self.assertEqual(monthlyTotals([(1, "2026-01-01", "Ahorro", "Savings", 100, "")]), [])
        with self.assertRaisesRegex(ValueError, "Movement #2"):
            monthlyTotals([(2, "invalid", "Gasto", "Bad date", 100, "")])
        app = Application(self.root, self.connection)
        self.root.deiconify()
        self.root.update()
        self.assertEqual(app.monthlyTable.table.get_children(), ())
        chart = app.monthlyChart.chart
        self.assertTrue(any(chart.itemcget(item, "text") == "No income or expenses." for item in chart.find_all()))
        with self.connection:
            self.connection.execute("INSERT INTO movements (date, type, description, cents) VALUES ('2026-01-01', 'Ingreso', 'Zero', 0)")
        app.refresh()
        self.root.update()
        table = app.monthlyTable.table
        self.assertEqual(table.item(table.get_children()[0], "values"), ("2026-01", "0,00 €", "0,00 €", "0,00 €"))
        self.assertEqual(len(chart.find_withtag("income")), 1)
        zero = chart.coords(chart.find_withtag("zero")[0])[1]
        self.assertEqual(chart.coords(chart.find_withtag("profit")[0])[1:4:2], [zero, zero])
        with self.connection:
            self.connection.execute("INSERT INTO movements (date, type, description, cents) VALUES ('invalid', 'Gasto', 'Bad', 1)")
        app.refresh()
        self.assertIn("Movement #2", app.monthlyTable.message.get())
        self.assertIn("Movement #2", app.monthlyChart.error)

    def testCardRefundsCanOffsetExpenses(self):
        saveMovement(self.connection, "2024-01-01", "Ingreso", "Visa refund", "20")
        with self.connection:
            self.connection.execute("UPDATE movements SET account = 'Visa' WHERE description = 'Visa refund'")
        saveMovement(self.connection, "2024-01-02", "Gasto", "Purchase", "50")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        self.assertEqual(calculateSummary(getMovements(self.connection), True)[:3],
                         (0, 3000, 0))
        self.assertEqual(monthlyTotals(getMovements(self.connection), True),
                         [("2024-01", 0, 3000)])
        app.cardRefundsOffsetExpenses.set(True)
        app.changeRefundSetting()
        self.assertEqual(self.connection.execute(
            "SELECT value FROM app_settings WHERE key = 'card_refunds_offset_expenses'").fetchone(),
            ("1",))
        self.assertIn("Expenses: 30,00 €", app.summary.get())
        app.selectGeneralLegendMovements("income")
        self.assertEqual(app.table.get_children(), ())
        app.selectGeneralLegendMovements("expenses")
        refundRows = [
            item for item in app.table.get_children()
            if app.table.set(item, "description") == "Visa refund *"
            or app.table.set(item, "description") == "Visa refund"]
        self.assertEqual(len(refundRows), 1)
        self.assertEqual(
            app.table.set(refundRows[0], "type"), "Refund")
        app.table.selection_set(refundRows[0])
        app.tableFilter.updateSelectionSummary()
        self.assertIn(
            "Sum: -20,00 €",
            app.tableFilter.selectionSummary.get())
        app.selectMonthMovements("2024-01")
        allTypes = {
            app.table.set(item, "description"):
                app.table.set(item, "type")
            for item in app.table.get_children()
        }
        self.assertEqual(allTypes["Visa refund"], "Refund")

    def testIncomeMovementRowsUseBoldFont(self):
        saveMovement(self.connection, "2024-01-01", "Ingreso", "Income", "20")
        saveMovement(self.connection, "2024-01-02", "Gasto", "Expense", "5")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        rows = {
            app.table.set(item, "description"): item
            for item in app.table.get_children()
        }
        self.assertIn("__income_row", app.table.item(rows["Income"], "tags"))
        self.assertNotIn("__income_row", app.table.item(rows["Expense"], "tags"))
        boldName = str(app.table.tag_configure("__income_row", "font"))
        self.assertEqual(font.Font(root=app.table, name=boldName, exists=True).actual("weight"),
                         "bold")
        app.selectMonthMovements("2024-01")
        selectedRows = {
            app.table.set(item, "description"): item
            for item in app.table.get_children()
        }
        self.assertIn("__income_row",
                      app.table.item(selectedRows["Income"], "tags"))
        self.assertNotIn("__income_row",
                         app.table.item(selectedRows["Expense"], "tags"))

    def testMonthlyChartScrollsAcrossYears(self):
        movements = [(index + 1, f"{2025 + index // 12}-{index % 12 + 1:02d}-01", "Ingreso", "Income", 100, "")
                     for index in range(18)]
        with self.connection:
            self.connection.executemany("INSERT INTO movements (id, date, type, description, cents, account) VALUES (?, ?, ?, ?, ?, ?)", movements)
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        self.root.deiconify()
        self.root.geometry("720x440")
        self.root.update()
        self.assertEqual(len(app.monthlyTable.table.get_children()), 18)
        chart = app.monthlyChart.chart
        self.assertEqual(chart.xview()[0], 0)
        self.assertLess(chart.xview()[1], 1)
        self.assertEqual(len(chart.find_withtag("income")), 18)
        rows = app.monthlyChart.rows
        app.monthlyChart.setRows(rows[-12:])
        self.assertEqual(chart.xview()[0], 0.0)
        self.assertLessEqual(chart.xview()[1], 1.0)
        self.assertEqual(len(chart.find_withtag("income")), 12)
        app.monthlyChart.setRows(rows)
        chart.xview_moveto(0)
        self.root.geometry("800x440")
        self.root.update()
        self.assertEqual(chart.xview()[0], 0)
        widerStart = chart.xview()[1]
        self.root.geometry("1200x760")
        self.root.update()
        self.assertEqual(chart.xview()[0], 0.0)
        self.assertGreater(chart.xview()[1], widerStart)
        self.assertLessEqual(chart.xview()[1], 1.0)

    def testPeriodFiltersAllMainViewsAndPresets(self):
        for day, kind, description, amount in (
            ("2024-01-31", "Ingreso", "Before", "100"),
            ("2024-02-01", "Ingreso", "Start", "10"),
            ("2024-02-10", "Gasto", "Duplicate", "2"),
            ("2024-02-10", "Gasto", "Duplicate", "2"),
            ("2024-02-29", "Ingreso", "End", "5"),
            ("2024-03-01", "Gasto", "After", "20"),
        ):
            saveMovement(self.connection, day, kind, description, amount)
        with self.connection:
            self.connection.execute("INSERT INTO movements (date, type, description, cents) VALUES ('2024-01-01', 'Ajuste de saldo', 'Adjustment', 300)")
            self.connection.execute("INSERT INTO movements (date, type, description, cents) VALUES ('2024-02-15', 'Ajuste de saldo', 'Adjustment', 400)")
        app = Application(self.root, self.connection)
        firstDate, lastDate = self.connection.execute(
            "SELECT MIN(date), MAX(date) FROM movements").fetchone()
        first = date.fromisoformat(firstDate)
        last = date.fromisoformat(lastDate)
        months = (
            (last.year - first.year) * 12
            + last.month - first.month + 1)
        self.assertEqual(
            app.databaseDateRange.get(),
            f"Database: {firstDate} to {lastDate} | Months: {months}")
        app.periodStart.set("2024-02-01")
        app.periodEnd.set("2024-02-29")
        app.applyPeriod()
        self.assertEqual([app.table.set(item, "date") for item in app.table.get_children()],
                         ["2024-02-29", "2024-02-10", "2024-02-10", "2024-02-01",
                          "2024-02-01", "2024-02-01"])
        self.assertEqual(app.monthlyChart.rows, [("2024-02", 1500, 400)])
        self.assertEqual(app.monthlyTable.table.item(app.monthlyTable.table.get_children()[0], "values"),
                         ("2024-02", "11,00 €", "15,00 €", "4,00 €", "4,00 €"))
        self.assertIn("Current: 98,00 €", app.summary.get())
        self.assertIn("Profit: 11,00 €", app.summary.get())
        self.assertEqual(app.adjustmentValue.get(), "7,00 €")
        self.assertEqual(len(app.duplicatesTable.get_children()), 1)
        app.tableFilter.text.set("Start")
        self.assertIn("Current: 98,00 €", app.summary.get())
        self.assertIn("Profit: 11,00 €", app.summary.get())
        app.tableFilter.text.set("")
        app.openDuplicates()
        self.root.update()
        self.assertIn("Shown: 1", app.duplicatesTable.tableFilter.compactSummary.get())
        self.assertIn("Expenses: 4,00 €", app.summary.get())
        self.assertIn("Current: 98,00 €", app.summary.get())
        self.assertIn("Profit: 11,00 €", app.summary.get())
        app.periodStart.set("bad")
        with patch("Expenses.messagebox.showerror") as error:
            app.applyPeriod()
        error.assert_called_once()
        self.assertEqual(app.period, ("2024-02-01", "2024-02-29"))
        self.assertEqual((app.periodStart.get(), app.periodEnd.get()),
                         ("2024-02-01", "2024-02-29"))
        self.assertEqual(app.monthlyChart.rows, [("2024-02", 1500, 400)])
        app.periodStart.set("2024-03-01")
        with patch("Expenses.messagebox.showerror") as error:
            app.applyPeriod()
        error.assert_called_once()
        self.assertEqual(app.period, ("2024-02-01", "2024-02-29"))
        self.assertEqual((app.periodStart.get(), app.periodEnd.get()),
                         ("2024-02-01", "2024-02-29"))
        with patch("Expenses.date", wraps=date) as clock:
            clock.today.return_value = date(2024, 5, 31)
            app.setRecentPeriod(3)
            self.assertEqual(app.period, ("2024-03-01", "2024-05-31"))
            clock.today.return_value = date(2024, 2, 29)
            app.setRecentPeriod(12)
            self.assertEqual(app.period, ("2023-03-01", "2024-02-29"))
        app.setRecentPeriod(0)
        self.assertEqual(app.period, ("", ""))
        self.assertEqual(app.periodStart.get(), "2023-03-01")
        self.assertEqual(app.periodEnd.get(), "2024-03-01")
        self.assertEqual(app.periodMonths.get(), "13")
        self.assertEqual(len(app.table.get_children()), 8)
        self.assertIn("Profit: 91,00 €", app.summary.get())
        self.assertIn("Current: 98,00 €", app.summary.get())
        app.periodEnd.set("2024-01-31")
        app.applyPeriod()
        self.assertEqual(len(app.table.get_children()), 3)
        app.periodStart.set("2024-03-01")
        app.periodEnd.set("")
        app.applyPeriod()
        app.tabs.select(0)
        self.root.update()
        self.assertEqual([app.table.set(item, "date") for item in app.table.get_children()],
                         ["2024-03-01", "2024-03-01", "2024-03-01"])
        self.assertIn("Movements: 8", app.summary.get())
        self.assertIn("Profit: -20,00 €", app.summary.get())
        self.assertIn("Current: 98,00 €", app.summary.get())

    def testPeriodReportsInvalidMovementDates(self):
        with self.connection:
            self.connection.execute("INSERT INTO movements (date, type, description, cents) VALUES ('invalid', 'Ahorro', 'Bad date', 100)")
        app = Application(self.root, self.connection)
        app.periodStart.set("2024-01-01")
        app.applyPeriod()
        self.assertEqual(len(app.table.get_children()), 1)
        self.assertIn("cannot be filtered", app.monthlyChart.error)
        self.assertIn("cannot be filtered", app.monthlyTable.message.get())
        self.assertIn("Income: unavailable", app.summary.get())
        self.assertIn("Current: -1,00 €", app.summary.get())

    def testPeriodChangeRestoresInputsWhenEditorCannotFinish(self):
        saveMovement(self.connection, "2024-01-01", "Ingreso", "Income", "10")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        previous = (app.period, app.periodStart.get(), app.periodEnd.get(),
                    app.periodMonths.get(), app.summary.get())
        app.periodStart.set("2024-02-01")
        app.periodEnd.set("2024-02-29")
        with patch.object(app, "finishMovementAmountEdit", return_value=False):
            app.applyPeriod()
        self.assertEqual((app.period, app.periodStart.get(), app.periodEnd.get(),
                          app.periodMonths.get(), app.summary.get()), previous)

    def testDefaultPeriodAndAutomaticPeriodControls(self):
        from refreshApplication import refreshApplicationAction
        for day in ("2023-02-27", "2023-02-28", "2024-02-29", "2024-03-01"):
            saveMovement(self.connection, day, "Ingreso", day, "1")
        with patch("Expenses.date", wraps=date) as clock:
            clock.today.return_value = date(2024, 2, 29)
            with patch("Expenses.refreshApplicationAction", wraps=refreshApplicationAction) as refresh, patch.object(self.root, "report_callback_exception") as callbackError:
                app = Application(self.root, self.connection)
            refresh.assert_called_once()
            callbackError.assert_not_called()
            self.assertEqual(app.period, ("2023-03-01", "2024-02-29"))
            self.assertEqual(len(app.table.get_children()), 1)
            self.assertEqual(app.periodMonths.get(), "12")
            controls = app.periodControls
            entries = {str(child.cget("textvariable")): child for child in controls.winfo_children() if isinstance(child, ttk.Entry)}
            start = entries[str(app.periodStart)]
            end = entries[str(app.periodEnd)]
            months = entries[str(app.periodMonths)]
            self.assertFalse(any(isinstance(child, ttk.Button) and child.cget("text") == "Apply" for child in controls.winfo_children()))
            self.root.deiconify()
            self.root.update()
            start.focus_force()
            self.root.update()
            app.periodStart.set("2024-02-01")
            end.focus_force()
            self.root.update()
            self.assertEqual(app.period, ("2024-02-01", "2024-02-29"))
            self.assertEqual(app.periodMonths.get(), "1")
            app.periodEnd.set("2024-03-01")
            months.focus_force()
            self.root.update()
            self.assertEqual(app.period, ("2024-02-01", "2024-03-01"))
            self.assertEqual(app.periodMonths.get(), "2")
            app.periodMonths.set("2")
            start.focus_force()
            self.root.update()
            self.assertEqual(app.period, ("2024-01-01", "2024-02-29"))
            self.assertEqual(app.periodMonths.get(), "2")
            app.periodMonths.set("0")
            with patch("Expenses.messagebox.showerror") as error:
                app.applyRecentMonths()
            error.assert_called_once()
            self.assertEqual(app.period, ("2024-01-01", "2024-02-29"))
            self.assertEqual(app.periodMonths.get(), "2")
            app.setRecentPeriod(0)
            self.assertEqual(app.period, ("", ""))
            self.assertEqual(len(app.table.get_children()), 4)

    def testSummaryHeadersNeverWrap(self):
        app = Application(self.root, self.connection)
        self.assertEqual(app.summaryLabel.cget("wraplength"), 0)
        for label in app.summaryMetricLabels.values():
            self.assertEqual(label.cget("wraplength"), 0)

    def testDatabaseRangeShowsCoveredMonths(self):
        saveMovement(
            self.connection, "2024-01-01", "Gasto", "First", "1")
        saveMovement(
            self.connection, "2024-03-31", "Gasto", "Last", "1")
        app = Application(self.root, self.connection)
        self.assertIn(
            "Database: 2024-01-01 to 2024-03-31", app.databaseDateRange.get())
        self.assertIn(
            " | Months: 3",
            app.databaseDateRange.get())

    def testDatabaseRangeExcludesInvalidDateFormats(self):
        saveMovement(self.connection, "2024-02-01", "Ingreso", "Valid", "10")
        with self.connection:
            self.connection.execute(
                "INSERT INTO movements (date, type, description, cents) "
                "VALUES ('20240101', 'Gasto', 'Invalid', 100)")
        app = Application(self.root, self.connection)
        self.assertIn("Database: 2024-02-01 to 2024-02-01", app.databaseDateRange.get())
        self.assertIn("Movements: 2", app.summary.get())
        self.assertIn("Income: unavailable", app.summary.get())

    def testMonthlyChartVerticalRoundedLabelsAndResize(self):
        app = Application(self.root, self.connection)
        self.root.geometry("720x440")
        self.root.deiconify()
        self.root.update()
        app.monthlyChart.setRows([("2024-01", 1049, 1050), ("2024-02", 0, 50), ("2024-03", 123456, 0)])
        chart = app.monthlyChart.chart
        labels = chart.find_withtag("value-label")
        self.assertEqual([chart.itemcget(item, "text") for item in labels], ["1235", "0", "1235", "0", "1", "-1", "10", "11", "0"])
        self.assertTrue(all(float(chart.itemcget(item, "angle")) == 90 for item in labels))
        smallChart = app.monthlyTabs.winfo_height()
        smallMovements = app.tabs.winfo_height()
        self.root.geometry("1000x800")
        self.root.update()
        self.assertGreater(app.monthlyTabs.winfo_height() - smallChart, 100)
        self.assertGreater(app.tabs.winfo_height() - smallMovements, 100)
        self.assertGreater(app.monthlyTabs.winfo_height(), app.tabs.winfo_height())

    def testBankBalanceAdjustmentPersistsWithoutAffectingComparison(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "balance.sqlite3"
            connection = openDatabase(path)
            saveMovement(connection, "2026-01-01", "Ingreso", "Initial", "3829,51")
            app = Application(self.root, connection)
            app.setRecentPeriod(0)
            app.tableFilter.text.set("not present")
            self.assertEqual(app.adjustmentValue.get(), "0,00 €")
            app.adjustmentValue.set("-77,01")
            app.saveBalanceAdjustment()
            movements = getMovements(connection)
            self.assertEqual(calculateSummary(movements), (382951, 0, 0, 375250))
            self.assertEqual([(row[2], row[4]) for row in movements if row[2] == "Ajuste de saldo"], [("Ajuste de saldo", -7701)])
            self.assertEqual([row[1] for row in movements if row[2] == "Ajuste de saldo"], ["2026-01-01"])
            snapshot, _ = compareBank(connection, [], "0001-01-01", "9999-12-31")
            self.assertEqual(len(snapshot), 1)
            app.tableFilter.text.set("")
            self.assertIn("Current: 3752,50 €", app.summary.get())
            self.assertIn("Profit: 3829,51 €", app.summary.get())
            self.assertTrue(any(app.table.set(item, "type") == "Balance adjustment" for item in app.table.get_children()))
            app.tableFilter.text.set("Initial")
            self.assertIn("Current: 3752,50 €", app.summary.get())
            app.periodStart.set("2026-01-15")
            app.periodEnd.set("2026-01-15")
            app.applyPeriod()
            self.assertEqual(connection.execute(
                "SELECT date FROM movements WHERE type = 'Ajuste de saldo'").fetchone(),
                ("2026-01-15",))
            connection.close()
            reopened = openExistingDatabase(path)
            self.assertEqual(calculateSummary(getMovements(reopened))[3], 375250)
            app = Application(self.root, reopened)
            self.assertEqual(app.adjustmentValue.get(), "-77,01 €")
            app.adjustmentValue.set("-70,00")
            app.saveBalanceAdjustment()
            self.assertEqual(calculateSummary(getMovements(reopened))[3], 375951)
            self.assertEqual(app.adjustmentValue.get(), "-70,00 €")
            reopened.close()

    def testBankBalanceAdjustmentRejectsInvalidAndStaleValues(self):
        saveMovement(self.connection, "2026-01-01", "Ingreso", "Initial", "100")
        app = Application(self.root, self.connection)
        app.adjustmentValue.set("invalid")
        with patch("Expenses.messagebox.showerror") as error:
            app.saveBalanceAdjustment()
            error.assert_called_once()
        app.adjustmentValue.set("0")
        app.saveBalanceAdjustment()
        self.assertEqual(len(getMovements(self.connection)), 1)

        with self.connection:
            self.connection.execute("INSERT INTO movements (date, type, description, cents) VALUES ('2026-01-02', 'Ajuste de saldo', 'External', 100)")
        app.adjustmentValue.set("50")
        with patch("Expenses.messagebox.showerror") as error:
            app.saveBalanceAdjustment()
            self.assertIn("saved adjustment changed", error.call_args.args[1])
        self.assertEqual(len(getMovements(self.connection)), 2)
        app.adjustmentValue.set("0,00 €")
        app.refresh()
        self.assertEqual(app.adjustmentValue.get(), "1,00 €")
        app.adjustmentValue.set("50")
        app.saveBalanceAdjustment()
        self.assertEqual(calculateSummary(getMovements(self.connection))[3], 15000)
        self.assertTrue(any(row[2] == "Ajuste de saldo" and row[4] == 4900 for row in getMovements(self.connection)))

    def testMovementDecompositionIsReversible(self):
        self.assertEqual(weightedCents(100, "0.29"), 29)
        self.assertEqual(
            splitMovementDate(
                "2024-01-31", "2024-02-01", False),
            "2024-02-01")
        self.assertEqual(
            splitMovementDate(
                "2024-01-31", "2024-03-01", False),
            "2024-01-31")
        saveMovement(self.connection, "2024-01-01", "Gasto", "Community payment", "100")
        saveMovement(self.connection, "2024-02-01", "Gasto", "Community payment", "100")
        with self.connection:
            self.connection.execute("INSERT INTO concepts (name) VALUES ('Community')")
            self.connection.execute(
                "UPDATE concept_categories SET category = 'Community' "
                "WHERE description = 'Community payment'")
        view = MovementDecompositionView(self.root, self.connection, lambda: None)
        view.selectedParentIds.update((1, 2))
        view.defaultFactor.set("1")
        view.preview([
            (1, "2024-01-10", "Gasto", "Water", 4000, ""),
            (2, "2024-01-20", "Gasto", "Electricity", 6000, ""),
            (3, "2024-02-10", "Gasto", "Elevator", 10000, ""),
        ])
        self.assertEqual([view.assignments[index][0] for index in range(3)], [1, 1, 2])
        self.assertEqual(
            [view.table.set(item, "detail") for item in ("0", "1", "2")],
            ["Water", "Electricity", "Elevator"])
        self.assertTrue(all(view.table.set(item, "factor") == "1"
                            for item in view.table.get_children()))
        view.keepParentDate.set(False)
        tables = {row[0] for row in self.connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'")}
        self.assertNotIn("movement_decompositions", tables)
        self.assertNotIn("decomposition_original_concepts", tables)
        with patch("showMovementDecomposition.messagebox.askyesno", return_value=True):
            view.apply()
        self.assertEqual(
            {(row[1], row[3], row[4]) for row in getMovements(self.connection)},
            {("2024-01-10", "Water", 4000),
             ("2024-01-20", "Electricity", 6000),
             ("2024-02-10", "Elevator", 10000)})
        self.assertEqual(self.connection.execute(
            "SELECT COUNT(*) FROM decomposition_original_movements").fetchone(),
            (2,))
        reopened = MovementDecompositionView(self.root, self.connection, lambda: None)
        reopened.selectedParentIds.update((1, 2))
        with patch("showMovementDecomposition.messagebox.showinfo"), patch(
                "showMovementDecomposition.messagebox.askyesno",
                return_value=True):
            reopened.undo()
        self.assertEqual(self.connection.execute(
            "SELECT COUNT(*) FROM movement_concepts").fetchone(), (0,))
        self.assertEqual(self.connection.execute(
            "SELECT COUNT(*) FROM decomposition_original_movements").fetchone(),
            (0,))
        self.assertEqual(
            {(row[1], row[3], row[4]) for row in getMovements(self.connection)},
            {("2024-01-01", "Community payment", 10000),
             ("2024-02-01", "Community payment", 10000)})

    def testMovementDecompositionSelectsMultipleParentMovements(self):
        saveMovement(self.connection, "2024-01-01", "Gasto", "Older", "10")
        saveMovement(self.connection, "2024-02-01", "Gasto", "Newer", "20")
        saveMovement(self.connection, "2024-03-01", "Gasto", "Other", "30")
        with self.connection:
            self.connection.execute(
                "UPDATE concept_categories SET category = 'Home' "
                "WHERE description IN ('Older', 'Newer')")
            self.connection.execute("INSERT OR IGNORE INTO concepts (name) VALUES ('Home')")
            self.connection.execute("INSERT OR IGNORE INTO concepts (name) VALUES ('Other')")
            self.connection.execute(
                "UPDATE concept_categories SET category = 'Other' "
                "WHERE description = 'Other'")
        view = MovementDecompositionView(
            self.root, self.connection, lambda: None,
            dateDescending=False, initialMovement=2)
        self.assertEqual(view.parentTable.set("2", "use"), "Yes")
        self.assertEqual(view.parentTable.set("1", "use"), "No")
        view.parentTable.selection_set("1", "2")
        view.useSelectedParents()
        self.assertEqual(view.selectedParentIds, {1, 2})
        view.close()
        descending = MovementDecompositionView(
            self.root, self.connection, lambda: None,
            dateDescending=True, initialMovement=1)
        self.assertEqual(list(descending.parentTable.get_children()), ["1", "3", "2"])
        descending.close()
        multiple = MovementDecompositionView(
            self.root, self.connection, lambda: None,
            initialMovements=[1, 2])
        self.assertEqual(multiple.selectedParentIds, {1, 2})
        self.assertEqual(multiple.parentTable.set("1", "use"), "Yes")
        self.assertEqual(multiple.parentTable.set("2", "use"), "Yes")
        multiple.close()

    def testUnselectedParentDoesNotCloseSelectedSplitWindow(self):
        saveMovement(self.connection, "2026-03-26", "Gasto", "Selected", "100")
        saveMovement(self.connection, "2026-03-27", "Gasto", "Other", "100")
        view = MovementDecompositionView(
            self.root, self.connection, lambda: None, initialMovement=1)
        view.preview([
            (1, "2026-03-28", "Gasto", "First detail", 1000, ""),
            (2, "2026-04-05", "Gasto", "Later detail", 2000, ""),
        ])
        self.assertEqual(
            [candidate[0][0] if candidate[0] else None
             for candidate in view.previewCandidates], [1, 1])
        self.assertEqual(len(view.assignments), 2)

    def testSplitPreviewKeepsUnmatchedParentsAndCanIgnoreChildRows(self):
        saveMovement(self.connection, "2024-01-01", "Gasto", "First", "10")
        saveMovement(self.connection, "2024-02-01", "Gasto", "Second", "20")
        view = MovementDecompositionView(
            self.root, self.connection, lambda: None)
        view.selectedParentIds.update((1, 2))
        view.preview([
            (1, "2024-01-10", "Gasto", "Used child", 400, ""),
            (2, "2024-03-10", "Gasto", "Ignored child", 300, ""),
        ])
        view.table.selection_set("1")
        view.removeSelectedDetail()
        self.assertNotIn(
            "Ignored child",
            [view.table.set(item, "detail")
             for item in view.table.get_children()])
        self.assertEqual(
            view.parentTable.set("2", "amount"), "20,00 €")
        self.assertEqual(
            view.parentTable.set("2", "concept"), "Second")
        with patch("showMovementDecomposition.messagebox.askyesno",
                   return_value=True):
            view.apply()
        rows = {row[3]: row[4] for row in getMovements(self.connection)}
        self.assertIn("Second", rows)
        self.assertEqual(rows["Second"], 2000)
        self.assertIn("Used child", rows)

    def testMovementDecompositionUsesSavedChildDatabase(self):
        saveMovement(
            self.connection, "2024-01-01", "Gasto", "Parent payment", "10")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "child.sqlite3"
            child = openDatabase(path)
            saveMovement(
                child, "2024-01-10", "Gasto", "Child detail", "10")
            child.execute(
                "INSERT INTO concepts (name) VALUES ('Utilities')")
            child.execute(
                "UPDATE concept_categories SET category = 'Utilities' "
                "WHERE description = 'Child detail'")
            child.commit()
            child.close()
            view = MovementDecompositionView(
                self.root, self.connection, lambda: None, initialMovement=1)
            with patch(
                    "showMovementDecomposition.filedialog.askopenfilename",
                    return_value=str(path)):
                view.selectSavedChildDatabase()
            self.assertEqual(view.childDatabase.get(), "child.sqlite3")
            view.defaultFactor.set("1")
            view.preview(view.childFileRows)
            self.assertEqual(len(view.assignments), 1)
            self.assertEqual(view.previewCandidates[0][2], "Child detail")
            with patch("showMovementDecomposition.messagebox.askyesno",
                       return_value=True):
                view.apply()
            self.assertEqual(
                self.connection.execute(
                    "SELECT category FROM concept_categories "
                    "WHERE description = 'Child detail'").fetchone(),
                ("Utilities",))

    def testChartSplitUsesRollingThirtyDayChildWindow(self):
        saveMovement(
            self.connection, "2026-01-10", "Gasto", "Parent", "100")
        view = MovementDecompositionView(
            self.root, self.connection, lambda: None,
            initialMovement=1, initialMonth="2026-01")
        view.defaultFactor.set("1")
        view.preview([
            (1, "2026-02-09", "Gasto", "Day 30", 1000, ""),
            (2, "2026-02-10", "Gasto", "Day 31", 1000, ""),
        ])
        self.assertTrue(view.useMonthChild.get())
        self.assertEqual(
            [view.table.set(item, "include") for item in ("0", "1")],
            ["Add", "Skip"])
        self.assertIn(
            "outside parent 30 days", view.table.set("1", "parent"))
        view.useMonthChild.set(False)
        view.recalculate()
        self.assertEqual(
            [view.table.set(item, "include") for item in ("0", "1")],
            ["Add", "Add"])

    def testSplitBlocksSavedChildAfterDatabaseAliasChanges(self):
        saveMovement(
            self.connection, "2026-01-01", "Gasto", "Parent", "10")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "child.sqlite3"
            child = openDatabase(path)
            saveMovement(
                child, "2026-01-05", "Gasto", "Child", "2")
            child.close()
            view = MovementDecompositionView(
                self.root, self.connection, lambda: None,
                initialMovement=1)
            with patch(
                    "showMovementDecomposition.filedialog.askopenfilename",
                    return_value=str(path)):
                view.selectSavedChildDatabase()
            view.defaultFactor.set("1")
            view.preview(view.childFileRows)
            with patch("showMovementDecomposition.messagebox.askyesno",
                       return_value=True):
                view.apply()
            child = openDatabase(path)
            reopened = MovementDecompositionView(
                self.root, self.connection, lambda: None,
                initialMovement=1,
                databaseChoices=[
                    ("Parent", self.connection),
                    ("Renamed child", child)])
            reopened.childDatabase.set("Renamed child")
            reopened.changeChildDatabase()
            self.assertEqual(len(reopened.assignments), 0)
            self.assertEqual(
                reopened.table.set("0", "include"), "Already")
            child.close()

    def testMovementDecompositionShowsOnlyExpenses(self):
        saveMovement(
            self.connection, "2024-01-01", "Gasto", "Expense parent", "10")
        saveMovement(
            self.connection, "2024-01-02", "Ingreso", "Income parent", "10")
        child = openDatabase(":memory:")
        saveMovement(child, "2024-01-10", "Gasto", "Expense child", "10")
        saveMovement(child, "2024-01-11", "Ingreso", "Income child", "10")
        view = MovementDecompositionView(
            self.root, self.connection, lambda: None,
            databaseChoices=[("Parent", self.connection), ("Child", child)])
        self.assertEqual(
            [view.parentTable.set(item, "concept")
             for item in view.parentTable.get_children()],
            ["Expense parent"])
        view.childDatabase.set("Child")
        view.changeChildDatabase()
        self.assertEqual(
            [candidate[2] for candidate in view.previewCandidates],
            ["Expense child"])
        self.assertEqual(tuple(map(str, view.window.wm_resizable())), ("1", "1"))
        view.close()
        child.close()

    def testMovementSplitCanStartInCategoryMode(self):
        saveMovement(
            self.connection, "2024-01-01", "Gasto",
            "General expense", "10")
        self.connection.execute(
            "UPDATE concept_categories SET category = 'COMUN' "
            "WHERE description = 'General expense'")
        view = MovementDecompositionView(
            self.root, self.connection, lambda: None,
            initialMovement=1, initialCategory="COMUN")
        self.assertEqual(
            view.childDatabase.get(),
            view.CATEGORY_EXPENSE_MONTH)
        self.assertEqual(
            view.categoryExpenseCategory.get(), "COMUN")
        self.assertEqual(
            view.categoryExpenseControls.winfo_manager(), "pack")
        view.close()

    def testMovementSplitCanStartWithCategoryChoices(self):
        saveMovement(
            self.connection, "2024-01-01", "Gasto",
            "General expense", "10")
        view = MovementDecompositionView(
            self.root, self.connection, lambda: None,
            initialMovement=1, splitInCategories=True)
        self.assertEqual(
            view.childDatabase.get(), view.CATEGORY_SPLIT)
        self.assertEqual(
            view.categorySplitControls.winfo_manager(), "pack")
        view.close()

    def testMovementSplitSwitchesControlsAfterToolbarReflows(self):
        saveMovement(self.connection, "2024-01-01", "Gasto", "Expense", "10")
        view = MovementDecompositionView(self.root, self.connection, lambda: None, initialMovement=1)
        view.window.geometry("720x600")
        self.root.update()
        view.childDatabase.set(view.CATEGORY_SPLIT)
        view.changeChildDatabase()
        self.root.update()
        self.assertTrue(view.categorySplitControls.winfo_ismapped())
        view.childDatabase.set(view.CATEGORY_EXPENSE_MONTH)
        view.changeChildDatabase()
        self.root.update()
        self.assertTrue(view.categoryExpenseControls.winfo_ismapped())
        self.assertFalse(view.categorySplitControls.winfo_ismapped())
        view.childDatabase.set(view.CATEGORY_SPLIT)
        view.changeChildDatabase()
        self.root.update()
        self.assertTrue(view.categorySplitControls.winfo_ismapped())
        view.close()

    def testMovementSplitModesSelectTheirChildSource(self):
        parent = openDatabase(":memory:")
        child = openDatabase(":memory:")
        try:
            saveMovement(
                parent, "2024-01-01", "Gasto", "Parent", "10")
            databaseView = MovementDecompositionView(
                self.root, parent, lambda: None,
                databaseChoices=[("Parent", parent), ("Child", child)],
                initialMovement=1, splitInOtherSql=True)
            self.assertEqual(
                databaseView.childDatabase.get(), "Child")
            databaseView.close()
            categoryView = MovementDecompositionView(
                self.root, parent, lambda: None,
                initialMovement=1, initialCategory="Food")
            self.assertEqual(
                categoryView.childDatabase.get(),
                categoryView.CATEGORY_EXPENSE_MONTH)
            categoryView.close()
        finally:
            child.close()
            parent.close()

    def testSplitDistributesAcrossCategoriesWithLimits(self):
        saveMovement(
            self.connection, "2024-01-01", "Gasto",
            "Parent one", "100")
        saveMovement(
            self.connection, "2024-02-01", "Gasto",
            "Parent two", "80")
        view = MovementDecompositionView(
            self.root, self.connection, lambda: None,
            initialMovements=[1, 2])
        view.childDatabase.set(view.CATEGORY_SPLIT)
        view.splitCategories = ["Food", "Home", "Fun"]
        view.splitCategoryLimits = {
            "Food": "20", "Home": "Equal", "Fun": "Equal"}
        amounts = view.categorySplitAmounts(10000)
        self.assertEqual(
            amounts, {"Food": 2000, "Home": 4000, "Fun": 4000})
        view.refreshCategorySplitRows()
        self.assertEqual(len(view.previewCandidates), 6)
        for parentId in (1, 2):
            self.assertEqual(
                sum(candidate[3] for candidate in
                    view.previewCandidates
                    if candidate[0][0] == parentId),
                10000 if parentId == 1 else 8000)
        view.createNewDatabase.set(False)
        with patch(
                "showMovementDecomposition.messagebox.askyesno",
                return_value=True):
            view.apply()
        descriptions = {
            row[0] for row in self.connection.execute(
                "SELECT description FROM movements")}
        self.assertTrue({"Food", "Home", "Fun"} <= descriptions)
        self.assertTrue(
            {(category, concept) for category, concept
             in self.connection.execute(
                 "SELECT category, description "
                 "FROM concept_categories")}
            >= {
                ("Food", "Food"), ("Home", "Home"),
                ("Fun", "Fun")})

    def testSplitCategoryLimitsResetForEachMonth(self):
        saveMovement(
            self.connection, "2024-01-01", "Gasto",
            "Parent one", "100")
        saveMovement(
            self.connection, "2024-01-15", "Gasto",
            "Parent two", "80")
        saveMovement(
            self.connection, "2024-02-01", "Gasto",
            "Parent three", "60")
        view = MovementDecompositionView(
            self.root, self.connection, lambda: None,
            initialMovements=[1, 2, 3])
        view.childDatabase.set(view.CATEGORY_SPLIT)
        view.splitCategories = ["Food", "Home", "Fun"]
        view.splitCategoryLimits = {
            "Food": "20", "Home": "Equal", "Fun": "Equal"}
        view.refreshCategorySplitRows()
        byParent = {
            parentId: {
                candidate[2]: candidate[3]
                for candidate in view.previewCandidates
                if candidate[0][0] == parentId}
            for parentId in (1, 2, 3)}
        self.assertEqual(byParent[1]["Food"], 2000)
        self.assertNotIn("Food", byParent[2])
        self.assertEqual(byParent[3]["Food"], 2000)
        self.assertEqual(
            sum(candidate[3] for candidate in view.previewCandidates
                if candidate[2] == "Food"), 4000)
        for parentId, total in ((1, 10000), (2, 8000), (3, 6000)):
            self.assertEqual(
                sum(candidate[3] for candidate in view.previewCandidates
                    if candidate[0][0] == parentId), total)
        view.close()

    def testSplitPreviewTakesAvailableAmountFromOversizedChild(self):
        saveMovement(
            self.connection, "2024-01-01", "Gasto", "Parent", "200")
        view = MovementDecompositionView(
            self.root, self.connection, lambda: None, initialMovement=1)
        view.defaultFactor.set("1")
        view.preview([
            (1, "2024-01-02", "Gasto", "First", 10000, ""),
            (2, "2024-01-03", "Gasto", "Second", 5000, ""),
            (3, "2024-01-04", "Gasto", "Third", 10000, ""),
        ])
        self.assertEqual(len(view.assignments), 3)
        self.assertEqual(view.covered[1], 20000)
        self.assertEqual(view.table.set("2", "include"), "Add")
        self.assertEqual(view.table.set("2", "detail"), "Third")
        self.assertIn("partial:", view.table.set("2", "parent"))
        with patch("showMovementDecomposition.messagebox.askyesno",
                   return_value=True):
            view.apply()
        self.assertEqual(
            sorted(movement[4] for movement in getMovements(
                self.connection)),
            [5000, 5000, 10000])

    def testSplitControlsIgnoreRowsAndUndoSelection(self):
        saveMovement(
            self.connection, "2024-01-01", "Gasto", "Parent", "10")
        view = MovementDecompositionView(
            self.root, self.connection, lambda: None, initialMovement=1)
        view.preview([
            (1, "2024-01-02", "Gasto", "Child", 1000, ""),
        ])
        view.table.selection_set("0")
        view.removeSelectedDetail()
        self.assertEqual(view.previewCandidates, [])
        self.assertEqual(view.table.get_children(), ())
        view.preview([
            (1, "2024-01-02", "Gasto", "Child", 1000, ""),
        ])
        self.assertEqual(view.previewCandidates, [])
        view.close()

        view = MovementDecompositionView(
            self.root, self.connection, lambda: None, initialMovement=1)
        view.defaultFactor.set("1")
        view.preview([
            (1, "2024-01-02", "Gasto", "Child", 1000, ""),
        ])
        with patch("showMovementDecomposition.messagebox.askyesno",
                   return_value=True):
            view.apply()
        reopened = MovementDecompositionView(
            self.root, self.connection, lambda: None, initialMovement=1)
        with patch("showMovementDecomposition.messagebox.askyesno",
                   return_value=True):
            reopened.undo()
        self.assertEqual(
            self.connection.execute(
                "SELECT description FROM movements WHERE id = 1").fetchone(),
            ("Parent",))
        reopened.close()

    def testMovementDecompositionAddsExactManualSplits(self):
        saveMovement(self.connection, "2024-01-01", "Gasto", "Community payment", "100")
        view = MovementDecompositionView(
            self.root, self.connection, lambda: None,
            initialMovement=1)
        with patch("showMovementDecomposition.simpledialog.askinteger",
                   return_value=2):
            view.addManualSplits()
        self.assertEqual(len(view.previewCandidates), 2)
        self.assertEqual([row[1] for row in view.previewCandidates],
                         ["2024-01-01", "2024-01-01"])
        self.assertEqual([row[2] for row in view.previewCandidates],
                         ["Community payment 1", "Community payment 2"])
        self.assertEqual(sum(abs(row[3]) for row in view.previewCandidates), 10000)
        view.previewCandidates[1] = (*view.previewCandidates[1][:3], -4000,
                                     view.previewCandidates[1][4])
        view.recalculate()
        with (patch("showMovementDecomposition.messagebox.showerror") as error,
              patch("showMovementDecomposition.messagebox.askyesno",
                    return_value=False)):
            view.apply()
            error.assert_not_called()
        view.previewCandidates[1] = (*view.previewCandidates[1][:3], 5000,
                                     view.previewCandidates[1][4])
        view.recalculate()
        with patch("showMovementDecomposition.messagebox.askyesno",
                   return_value=True):
            view.apply()
        details = self.connection.execute(
            "SELECT description, cents FROM movements ORDER BY id").fetchall()
        self.assertEqual(details,
                         [("Community payment 1", 5000),
                          ("Community payment 2", 5000)])
        self.assertEqual(self.connection.execute(
            "SELECT COUNT(*) FROM decomposition_original_movements").fetchone(),
            (1,))
        self.assertEqual(self.connection.execute(
            "SELECT COUNT(*) FROM decomposition_created_movements").fetchone(),
            (2,))
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        self.assertEqual(len(app.table.get_children()), 2)
        self.assertEqual(
            {app.table.set(item, "description")
             for item in app.table.get_children()},
            {"Community payment 1 (Split: Community payment)",
             "Community payment 2 (Split: Community payment)"})
        self.assertTrue(all(":d:" not in item for item in app.table.get_children()))
        self.assertEqual(
            {app.table.set(item, "amount") for item in app.table.get_children()},
            {"50,00 €"})
        self.assertEqual(len(app.table.get_children()), 2)
        with patch("Expenses.messagebox.askyesno", return_value=True):
            app.undoSplitMovement(1)
        self.assertEqual(app.table.get_children(), ("1",))
        self.assertEqual(app.table.set("1", "description"), "Community payment")

    def testManualSplitsStayAboveSkippedRowsWithScrollbars(self):
        saveMovement(
            self.connection, "2024-01-01", "Gasto",
            "Community payment", "100")
        view = MovementDecompositionView(
            self.root, self.connection, lambda: None, initialMovement=1)
        with patch("showMovementDecomposition.simpledialog.askinteger",
                   return_value=2):
            view.addManualSplits()
        index = len(view.previewCandidates)
        view.previewCandidates.append(
            (None, "2023-01-01", "Older skipped detail", 100, ""))
        view.included[index] = True
        view.factors[index] = Decimal("1")
        view.recalculate()
        self.assertEqual(
            [view.table.set(item, "include")
             for item in view.table.get_children()], ["Add", "Add", "Skip"])
        self.assertTrue(view.table.cget("yscrollcommand"))
        self.assertTrue(view.parentTable.cget("yscrollcommand"))

    def testSplitFactorEnterMovesToNextRow(self):
        saveMovement(self.connection, "2024-01-01", "Gasto", "Payment", "100")
        view = MovementDecompositionView(
            self.root, self.connection, lambda: None, initialMovement=1)
        with patch("showMovementDecomposition.simpledialog.askinteger", return_value=2):
            view.addManualSplits()
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)):
            view.openSplitFactor("0")
            view.moveSplitFactor()
            self.assertEqual(view.factorEditItem, "1")
            view.cancelSplitFactor()
        view.window.destroy()

    def testSplitIncreaseRebalancesOtherChildren(self):
        saveMovement(
            self.connection, "2024-01-01", "Gasto",
            "Community payment", "100")
        view = MovementDecompositionView(
            self.root, self.connection, lambda: None, initialMovement=1)
        with patch("showMovementDecomposition.simpledialog.askinteger",
                   return_value=2):
            view.addManualSplits()
        view.factorEditItem = "0"
        view.factorEditor.delete(0, "end")
        view.factorEditor.insert(0, "1,4")
        view.saveSplitFactor()
        assigned = sorted(
            (index, amount)
            for _, _, _, _, _, _, _, _, _, index, amount
            in view.assignments)
        self.assertEqual(assigned, [(0, 7000), (1, 3000)])
        self.assertEqual(view.covered[1], 10000)
        view.factorEditItem = "0"
        view.factorEditor.delete(0, "end")
        view.factorEditor.insert(0, "3")
        view.saveSplitFactor()
        assigned = sorted(
            (index, amount)
            for _, _, _, _, _, _, _, _, _, index, amount
            in view.assignments)
        self.assertEqual(assigned, [(0, 10000)])
        self.assertEqual(view.factors[1], 0)

    def testUndoClearsSelectedParentsManualAndChildAssignments(self):
        saveMovement(
            self.connection, "2024-01-01", "Gasto", "Community payment",
            "100")
        view = MovementDecompositionView(
            self.root, self.connection, lambda: None, initialMovement=1)
        view.preview([
            (1, "2024-01-02", "Gasto", "Child detail", 1000, "")])
        with patch("showMovementDecomposition.simpledialog.askinteger",
                   return_value=2):
            view.addManualSplits()
        view.parentTable.selection_set("1")
        view.undo()
        self.assertEqual(len(view.previewCandidates), 1)
        self.assertIsNone(view.previewCandidates[0][0])
        self.assertEqual(
            [view.table.set(item, "include")
             for item in view.table.get_children()], ["Skip"])
        self.assertNotIn("assigned", view.table.item("0", "tags"))
        self.assertEqual(
            view.table.set("0", "detail"), "Child detail")

    def testSplitKeepsOriginalConceptForUnassignedRemainder(self):
        saveMovement(self.connection, "2024-01-01", "Gasto",
                     "Community payment", "100")
        view = MovementDecompositionView(
            self.root, self.connection, lambda: None, initialMovement=1)
        view.defaultFactor.set("1")
        view.preview([
            (1, "2024-01-10", "Gasto", "Water", 6000, "shared"),
        ])
        with patch("showMovementDecomposition.messagebox.askyesno",
                   return_value=True):
            view.apply()
        self.assertEqual(
            calculateSummary(getMovements(self.connection)),
            (0, 10000, 0, -10000))
        self.assertEqual(
            [(row[1], row[3], row[4], row[5])
             for row in getMovements(self.connection)],
            [("2024-01-01", "Community payment", 4000, ""),
             ("2024-01-01", "Water", 6000, "shared")])
        self.assertEqual(self.connection.execute(
            "SELECT originalConcept FROM decomposition_original_movements "
            "WHERE movementId = 1").fetchone(), ("",))

    def testOversizedChildUsesEarlierParentRemainingAmount(self):
        saveMovement(
            self.connection, "2024-01-01", "Gasto", "January", "100")
        saveMovement(
            self.connection, "2024-02-01", "Gasto", "February", "100")
        view = MovementDecompositionView(
            self.root, self.connection, lambda: None,
            initialMovements=[1, 2])
        view.defaultFactor.set("1")
        view.preview([
            (1, "2024-01-10", "Gasto", "January detail", 6000, ""),
            (2, "2024-02-10", "Gasto", "February detail", 10000, ""),
            (3, "2024-03-10", "Gasto", "Mortgage", 5000, ""),
        ])
        mortgage = next(
            index for index, candidate in enumerate(view.previewCandidates)
            if candidate[2] == "Mortgage")
        self.assertEqual(view.previewCandidates[mortgage][0][0], 1)
        self.assertEqual(view.covered[1], 10000)
        self.assertEqual(view.covered[2], 10000)
        self.assertEqual(view.table.set(str(mortgage), "include"), "Add")
        self.assertIn("partial:", view.table.set(
            str(mortgage), "parent"))
        self.assertIn("assigned", view.table.item(
            str(mortgage), "tags"))
        view.close()

    def testGenericPreviewCleansRepeatedBbvaAmounts(self):
        view = GenericView(self.root, lambda: self.connection, lambda: None)
        view.text.insert(
            "1.0", "Fecha\tConcepto\tFraccionar\tImporte\tSaldo\tNotas\n"
            "27 noviembreNov2026\tTraspaso a cuentaRecalculando\t\t"
            "−350,00EUR− 350,00 EUR\t1.752,64EUR1.752,64 EUR\t\n"
            "27 noviembreNov2026\tAbono de nóminaAportacion dani\t\t"
            "200,00EUR200,00 EUR\t2.102,64EUR2.102,64 EUR\t")
        view.prepareTable()
        self.assertEqual(view.fields["date"].current() - 1, 0)
        self.assertEqual(view.fields["amount"].current() - 1, 3)
        self.assertEqual(view.table.set("0", "0"), "2026-11-27")
        self.assertEqual(view.table.set("0", "3"), "-350,00 €")
        self.assertEqual(view.table.set("0", "4"), "1752,64 €")
        self.assertEqual(view.table.set("1", "3"), "200,00 €")
        view.window.destroy()

    def testMovementAmountCanBeEditedAndDeletedFromTable(self):
        saveMovement(self.connection, "2024-01-01", "Gasto", "Editable", "10")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        self.root.geometry("900x600")
        self.root.deiconify()
        self.root.update()
        item = app.table.get_children()[0]
        bounds = app.table.bbox(item, "amount")
        event = Mock(widget=app.table, x=bounds[0] + bounds[2] // 2,
                     y=bounds[1] + bounds[3] // 2)
        app.editMovementAmount(event)
        app.movementAmountEditors[app.table].delete(0, "end")
        app.movementAmountEditors[app.table].insert(0, "12,34")
        self.assertTrue(app.finishMovementAmountEdit())
        self.assertEqual(
            self.connection.execute(
                "SELECT cents FROM movements WHERE id = 1").fetchone(),
            (1234,))
        self.assertEqual(app.table.set(item, "amount"), "12,34 €")
        with patch("Expenses.messagebox.askyesno", return_value=True):
            app.deleteOneMovement(1)
        self.assertEqual(self.connection.execute(
            "SELECT COUNT(*) FROM movements").fetchone(), (0,))

    def testReducedSplitAmountReturnsToExistingRemainder(self):
        saveMovement(
            self.connection, "2024-01-01", "Gasto", "Community payment", "100")
        view = MovementDecompositionView(
            self.root, self.connection, lambda: None, initialMovement=1)
        view.defaultFactor.set("1")
        view.preview([
            (1, "2024-01-10", "Gasto", "Water", 6000, "shared"),
        ])
        with patch("showMovementDecomposition.messagebox.askyesno",
                   return_value=True):
            view.apply()
        app = Application(self.root, self.connection)
        identifier = self.connection.execute(
            "SELECT id FROM movements WHERE description = 'Water'").fetchone()[0]
        editor = Mock()
        editor.get.return_value = "50"
        app.movementAmountEdit = (
            editor, None, identifier, None, self.connection)
        self.assertTrue(app.finishMovementAmountEdit(refresh=False))
        self.assertEqual(
            sorted(self.connection.execute(
                "SELECT description, cents FROM movements").fetchall()),
            [("Community payment", 5000), ("Water", 5000)])

    def testReducedCompleteSplitRecreatesOriginalAmount(self):
        saveMovement(
            self.connection, "2024-01-01", "Gasto", "Community payment", "100")
        view = MovementDecompositionView(
            self.root, self.connection, lambda: None, initialMovement=1)
        with patch("showMovementDecomposition.simpledialog.askinteger",
                   return_value=2):
            view.addManualSplits()
        with patch("showMovementDecomposition.messagebox.askyesno",
                   return_value=True):
            view.apply()
        app = Application(self.root, self.connection)
        identifier = self.connection.execute(
            "SELECT id FROM movements "
            "WHERE description = 'Community payment 1'").fetchone()[0]
        editor = Mock()
        editor.get.return_value = "40"
        app.movementAmountEdit = (
            editor, None, identifier, None, self.connection)
        self.assertTrue(app.finishMovementAmountEdit(refresh=False))
        self.assertEqual(
            sorted(self.connection.execute(
                "SELECT description, cents FROM movements").fetchall()),
            [("Community payment", 1000),
             ("Community payment 1", 4000),
             ("Community payment 2", 5000)])

    def testDatabaseMergeAddsAllMovementsAndCategories(self):
        particular = [
            (1, "2024-01-01", "Gasto", "Transfer to common", 10000, ""),
            (2, "2024-01-02", "Ingreso", "Salary", 50000, ""),
        ]
        common = [
            (10, "2024-01-01", "Ingreso", "Personal contribution", 10000, ""),
            (11, "2024-01-05", "Gasto", "Electricity", 6000, ""),
            (12, "2024-01-06", "Gasto", "Food", 4000, ""),
        ]
        actions = list(mergeActions(particular, common))
        self.assertEqual([action[0] for action in actions],
                         ["Add from child", "Add from child", "Add from child"])
        applyDatabaseMerge(
            self.connection, common, [("Common", "")],
            {"Electricity": "Common", "Food": "Common"}, {11: "Power"})
        self.assertEqual(
            self.connection.execute(
                "SELECT category FROM concept_categories "
                "WHERE description = 'Electricity'").fetchone(), ("Common",))
        self.assertIn(("Common",), self.connection.execute(
            "SELECT name FROM concepts WHERE name = 'Common'").fetchall())
        self.assertEqual(
            self.connection.execute(
                "SELECT concept FROM movement_concepts").fetchone(), ("Power",))

    def testDatabaseMergeRecognizesPayrollAndShowsParentContext(self):
        parent = [
            (1, "2024-01-15", "Ingreso",
             "NOMINA ENERO 2024 EMPRESA S.A.", 150000, "Cuenta ...1234"),
            (2, "2024-01-16", "Gasto", "Rent", 80000, "Cuenta ...1234"),
            (3, "2024-02-15", "Ingreso",
             "NOMINA FEBRERO 2024 EMPRESA S.A.", 150000, "Cuenta ...1234"),
        ]
        child = [
            (10, "2024-01-15", "Ingreso",
             "NOMINA ENERO 2024 EMPRESA S.A.", 150000, ""),
            (11, "2024-01-17", "Gasto", "Coffee", 500, ""),
        ]
        actions = list(mergeActions(parent, child))
        self.assertEqual(
            [action[0] for action in actions],
            ["Already", "Add from child"])
        self.assertIn("another account", actions[0][2])
        rows = mergePreviewRows(parent, actions, contextRadius=1)
        self.assertTrue(any(
            action == "Context" and movement[3] == "Rent"
            for action, movement, _ in rows))
        self.assertEqual(
            [action for action, _, _ in rows if action != "Context"],
            ["Already", "Add from child"])
        descendingRows = mergePreviewRows(
            parent, actions, dateDescending=True)
        self.assertEqual(
            descendingRows[0][1][1], "2024-02-15")
        with self.connection:
            self.connection.executemany(
                "INSERT INTO movements "
                "(id, date, type, description, cents, account) "
                "VALUES (?, ?, ?, ?, ?, ?)", parent)
        view = DatabaseMergeView(
            self.root, self.connection, lambda: None)
        view.preview(child)
        tagged = {
            view.table.set(item, "action"): view.table.item(item, "tags")
            for item in view.table.get_children()}
        self.assertNotIn("already", tagged["Context"])
        self.assertNotIn("add", tagged["Context"])
        self.assertIn("already", tagged["Already"])
        self.assertIn("add", tagged["Add from child"])
        self.assertEqual(
            view.table.set(next(
                item for item in view.table.get_children()
                if view.table.set(item, "action") == "Already"),
                "type"),
            "Income")
        view.close()

    def testDatabaseMergeMatchesChildRowsOneToOne(self):
        parent = [
            (1, "2024-01-15", "Ingreso", "Salary", 100000, "") ]
        child = [
            (10, "2024-01-15", "Ingreso", "Salary", 100000, ""),
            (11, "2024-01-15", "Ingreso", "Salary", 100000, ""),
        ]
        self.assertEqual(
            [action[0] for action in mergeActions(parent, child)],
            ["Already", "Add from child"])

    def testDatabaseMergeProposesSavedReferenceCategory(self):
        self.connection.execute(
            "INSERT INTO concepts (name) VALUES ('Food')")
        self.connection.execute(
            "INSERT INTO concept_categories (description, category) "
            "VALUES ('MARKET', 'Food')")
        view = DatabaseMergeView(
            self.root, self.connection, lambda: None)
        movement = (
            10, "2024-01-17", "Gasto",
            "BANK MARKET 123", 500, "")
        view.childConcepts[10] = "Weekly market"
        view.preview([movement])
        item = next(
            item for item in view.table.get_children()
            if view.table.set(item, "action") == "Add from child")
        self.assertEqual(
            view.table.set(item, "category"), "Food")
        target = openDatabase(":memory:")
        try:
            applyDatabaseMerge(
                target, [movement], [], view.plannedAssignments([movement]),
                view.childConcepts)
            self.assertEqual(
                target.execute(
                    "SELECT category FROM concept_categories "
                    "WHERE description = 'Weekly market'").fetchone(),
                ("Food",))
        finally:
            target.close()
            view.close()

    def testTransferPairsDeleteOpposingMovements(self):
        movements = [
            (1, "2024-01-01", "Gasto", "Transfer to common", 10000, "Personal"),
            (2, "2024-01-03", "Ingreso", "Common contribution", 10000, "Common"),
            (3, "2024-01-04", "Gasto", "Coffee", 500, "Personal"),
        ]
        pairs = transferPairs(movements)
        self.assertEqual([(pair[0][0], pair[1][0]) for pair in pairs], [(1, 2)])
        with self.connection:
            self.connection.executemany(
                "INSERT INTO movements "
                "(id, date, type, description, cents, account) "
                "VALUES (?, ?, ?, ?, ?, ?)", movements)
        self.assertEqual(deleteTransferPairs(self.connection, pairs), 2)
        self.assertEqual(
            self.connection.execute("SELECT id FROM movements").fetchall(), [(3,)])

    def testTransferPairsIgnoreDuplicateOrdinaryConcepts(self):
        movements = [
            (1, "2024-01-01", "Gasto", "Coffee", 500, "Personal"),
            (2, "2024-01-02", "Ingreso", "Coffee", 500, "Personal"),
            (3, "2024-01-03", "Gasto", "Transfer to common", 500, "Personal"),
            (4, "2024-01-04", "Ingreso", "Common contribution", 500, "Common"),
        ]
        self.assertEqual(
            [(pair[0][0], pair[1][0]) for pair in transferPairs(movements)],
            [(3, 4)])

    def testTransferPairsMatchKrataPaymentCounterparty(self):
        movements = [
            (1, "2026-11-23", "Gasto", "To KRATA sa", 42350, ""),
            (2, "2026-12-01", "Ingreso", "Pago de KRATA S.A.", 42350, ""),
            (3, "2026-11-24", "Gasto", "Coffee", 42350, ""),
            (4, "2026-11-25", "Ingreso", "Store", 42350, "")]
        pairs = transferPairs(movements)
        self.assertEqual(
            [(pair[0][0], pair[1][0]) for pair in pairs], [(1, 2)])

    def testTransferPairsTableShowsBothSidesAndDeleteColumn(self):
        with self.connection:
            self.connection.executemany(
                "INSERT INTO movements "
                "(date, type, description, cents, account) "
                "VALUES (?, ?, ?, ?, ?)",
                [("2024-01-01", "Gasto", "Transfer to common", 1000, "A"),
                 ("2024-01-02", "Ingreso", "Common contribution", 1000, "B")])
        view = TransferPairsView(
            self.root, self.connection, lambda: None)
        self.assertEqual(tuple(view.table["columns"]), (
            "expenseDate", "expense", "expenseAmount", "expenseType",
            "incomeDate", "income", "incomeAmount", "incomeType",
            "reason", "delete"))
        self.assertEqual(view.table.set("0", "expenseAmount"), "10,00 €")
        self.assertEqual(view.table.set("0", "incomeAmount"), "10,00 €")
        self.assertEqual(view.table.set("0", "expenseType"), "Gasto")
        self.assertEqual(view.table.set("0", "incomeType"), "Ingreso")
        view.close()

    def testBankComparisonReviewAndApply(self):
        with self.connection:
            self.connection.executemany(
                "INSERT INTO movements (date, type, description, cents, account) VALUES (?, ?, ?, ?, ?)",
                (("2026-04-02", "Gasto", "Coffee", 1000, "Old Bank"), ("2026-04-02", "Gasto", "Coffee", 1000, "Bank"),
                 ("2026-04-03", "Gasto", "Other account", 500, "Other"), ("2026-04-04", "Ahorro", "Savings", 100, "Bank"),
                 ("2026-05-01", "Gasto", "Outside period", 100, "Bank"), ("2026-04-25", "Gasto", "Extra", 300, "Bank")),
            )
        before = getMovements(self.connection)
        updates = []
        view = BankComparisonView(self.root, lambda: self.connection, lambda: updates.append(True))
        view.excludeLastDay.set(False)
        view.text.insert("1.0", "Date\tDescription\tAmount\tAccount\n2026-04-02\tCoffee\t-10\tBank\n2026-04-30\tSalary\t100\tBank")
        view.prepareTable()
        view.importButton.invoke()
        self.assertEqual(getMovements(self.connection), before)
        self.assertIn("2026-04-02 to 2026-04-30", view.comparisonSummary.get())
        self.assertEqual([(action, reference) for action, reference, _, _ in view.differences], [("Already", 2), ("Add", 3), ("Delete", 1), ("Delete", 3), ("Delete", 6)])
        self.assertEqual([view.differencesTable.set(item, "action") for item in view.differencesTable.get_children()], ["Add", "Delete", "Delete", "Delete", "Already"])
        self.assertEqual([view.differencesTable.set(str(index), "planned") for index in range(5)], ["No", "Yes", "Yes", "Yes", "Yes"])
        self.assertEqual(
            view.planSummary.get(), " |  To add: 1  |  To delete: 3")
        view.differencesFilter.text.set("Coffee")
        view.differencesFilter.text.set("")
        self.assertEqual(view.differencesTable.get_children(), ("1", "4", "3", "2", "0"))
        self.assertIn("Add", view.differencesTable.item("1", "tags"))
        self.assertIn("Delete", view.differencesTable.item("2", "tags"))
        self.assertEqual(view.comparisonScope.get(), "")
        self.assertEqual([view.comparisonValues[("Income", source)].get() for source in ("bank", "database", "difference")], ["100,00 €", "0,00 €", "100,00 €"])
        self.assertEqual([view.comparisonValues[("Expenses", source)].get() for source in ("bank", "database", "difference")], ["10,00 €", "28,00 €", "-18,00 €"])
        self.assertEqual([view.comparisonValues[(name, "applied")].get() for name in ("Income", "Expenses", "Balance")], ["0,00 €", "0,00 €", "0,00 €"])
        self.assertIs(view.refundOption, view.incomeOption)
        self.assertIsInstance(view.refundOption, ttk.Checkbutton)
        buttons = view.actionBar.winfo_children()
        self.assertEqual(
            [button.cget("text") for button in buttons
             if isinstance(button, ttk.Button)],
            ["Select all", "Apply Yes", "Apply No", "Set Add", "Set Delete"])
        view.differencesTable.selection_set("0")
        with patch("showBankComparison.messagebox.showinfo"):
            buttons[1].invoke()
        self.assertEqual(view.differencesTable.set("0", "planned"), "No")
        buttons[3].invoke()
        buttons[1].invoke()
        self.assertEqual(view.differencesTable.set("0", "action"), "Add")
        self.assertIn("Add", view.differencesTable.item("0", "tags"))
        self.assertEqual(view.differencesTable.get_children()[0], "1")
        self.assertEqual(view.differencesTable.set("0", "planned"), "Yes")
        self.assertEqual(view.comparisonValues[("Expenses", "applied")].get(), "-10,00 €")
        self.assertEqual(view.comparisonValues[("Balance", "applied")].get(), "10,00 €")
        with patch("showBankComparison.messagebox.askyesno", return_value=False) as confirm:
            view.acceptChanges()
            self.assertIn("may be duplicates", confirm.call_args.args[1])
        self.assertEqual(getMovements(self.connection), before)
        buttons[4].invoke()
        self.assertEqual(view.differencesTable.set("0", "action"), "Delete")
        self.assertIn("Delete", view.differencesTable.item("0", "tags"))
        self.assertEqual(view.differencesTable.set("0", "planned"), "Yes")
        self.assertEqual(view.comparisonValues[("Expenses", "applied")].get(), "10,00 €")
        self.assertEqual(view.comparisonValues[("Balance", "applied")].get(), "-10,00 €")
        buttons[2].invoke()
        self.assertEqual(view.differencesTable.set("0", "planned"), "No")
        self.assertEqual(view.comparisonValues[("Balance", "applied")].get(), "0,00 €")
        buttons[1].invoke()
        view.differencesTable.selection_set("1")
        with patch("showBankComparison.messagebox.showinfo") as unavailable:
            buttons[4].invoke()
            unavailable.assert_called_once()
        self.assertEqual(view.differencesTable.set("1", "action"), "Add")
        view.differencesTable.selection_set("1", "2", "3", "4")
        buttons[1].invoke()
        self.assertEqual(view.differencesTable.set("2", "planned"), "Yes")
        self.assertEqual(view.planSummary.get(), " |  To add: 1  |  To delete: 4")
        view.differencesTable.selection_remove(*view.differencesTable.selection())
        self.assertEqual(view.differencesTable.selection(), ())
        view.table.selection_remove("1")
        with patch("showBankComparison.messagebox.showerror") as error:
            view.acceptChanges()
            error.assert_called_once()
        self.assertEqual(getMovements(self.connection), before)
        view.table.selection_add("1")
        with patch("showBankComparison.messagebox.askyesno", return_value=False):
            view.acceptChanges()
        self.assertEqual(getMovements(self.connection), before)
        with patch("showBankComparison.messagebox.askyesno", return_value=True), patch("showBankComparison.messagebox.showinfo"):
            view.acceptChanges()
        rows = getMovements(self.connection)
        self.assertEqual(len(rows), 3)
        self.assertTrue(any(row[3] == "Salary" and row[5] == "Bank" for row in rows))
        self.assertFalse(any(row[0] == 1 for row in rows))
        self.assertFalse(any(row[0] == 2 for row in rows))
        self.assertFalse(any(row[3] == "Extra" for row in rows))
        self.assertEqual(calculateSummary(rows)[3], 9800)
        self.assertEqual(updates, [True])

    def testPartialBankSelectionDoesNotPreselectDeletions(self):
        saveMovement(self.connection, "2026-04-02", "Gasto", "Existing", "10")
        before = getMovements(self.connection)
        view = BankComparisonView(self.root, lambda: self.connection, lambda: None)
        view.excludeLastDay.set(False)
        view.text.insert("1.0", "Date\tDescription\tAmount\n2026-04-02\tNew\t-5\n2026-04-03\tOther\t-2")
        view.prepareTable()
        view.table.selection_remove("1")
        view.compare()
        self.assertEqual([view.differencesTable.set(item, "planned") for item in view.differencesTable.get_children()], ["Yes", "No"])
        self.assertIn("deletions are not preselected", view.comparisonScope.get())
        self.assertEqual(view.planSummary.get(), " |  To add: 1  |  To delete: 0")
        self.assertEqual(getMovements(self.connection), before)

    def testComparisonCanExcludeLastStatementDay(self):
        saveMovement(self.connection, "2026-11-26", "Gasto", "Missing", "3")
        saveMovement(self.connection, "2026-11-27", "Gasto", "Incomplete day", "10")
        before = getMovements(self.connection)
        view = BankComparisonView(self.root, lambda: self.connection, lambda: None)
        view.text.insert("1.0", "Date\tDescription\tAmount\n2026-11-25\tSalary\t100\n2026-11-27\tPurchase\t-10\n2026-11-27\tOther\t-2")
        view.prepareTable()
        view.notebook.select(view.frame)
        self.root.deiconify()
        view.window.geometry("720x440")
        self.root.update()
        option = next(child for child in view.importButton.master.winfo_children()
                      if isinstance(child, ttk.Checkbutton) and child.cget("variable") == str(view.excludeLastDay))
        self.assertTrue(option.winfo_ismapped())
        self.assertLessEqual(option.winfo_x() + option.winfo_width(), option.master.winfo_width())
        view.compare()
        self.assertIn("2026-11-25 to 2026-11-26", view.comparisonSummary.get())
        self.assertIn("Excluded: 2026-11-27", view.comparisonSummary.get())
        self.assertEqual([action for action, _, _, _ in view.differences], ["Add", "Delete"])
        self.assertEqual(view.planSummary.get(), " |  To add: 1  |  To delete: 1")
        self.assertTrue(all(movement[0] != "2026-11-27" for _, _, movement, _ in view.differences))
        view.table.selection_remove("1", "2")
        view.compare()
        self.assertEqual(view.planSummary.get(), " |  To add: 1  |  To delete: 1")
        view.selectAll()
        view.compare()
        view.excludeLastDay.set(False)
        with patch("showBankComparison.messagebox.showerror") as error:
            view.acceptChanges()
            error.assert_called_once()
        self.assertEqual(getMovements(self.connection), before)
        view.compare()
        self.assertIn("2026-11-25 to 2026-11-27", view.comparisonSummary.get())
        self.assertTrue(any(movement[0] == "2026-11-27" for _, _, movement, _ in view.differences))
        view.excludeLastDay.set(True)
        view.compare()
        with patch("showBankComparison.messagebox.askyesno", return_value=True), patch("showBankComparison.messagebox.showinfo"):
            view.acceptChanges()
        self.assertTrue(any(row[1] == "2026-11-27" and row[3] == "Incomplete day" for row in getMovements(self.connection)))

    def testExcludingOnlyDayFailsSafely(self):
        view = BankComparisonView(self.root, lambda: self.connection, lambda: None)
        view.text.insert("1.0", "Date\tDescription\tAmount\n2026-11-27\tPurchase\t-10")
        view.prepareTable()
        with patch("showBankComparison.messagebox.showerror") as error:
            view.compare()
        self.assertIn("only one day", error.call_args.args[1])
        self.assertIsNone(view.review)
        view.excludeLastDay.set(False)
        view.compare()
        self.assertEqual(view.differences[0][0], "Add")

    def testExcludingAllSelectedRowsFailsSafely(self):
        saveMovement(self.connection, "2026-11-25", "Gasto", "Existing", "10")
        before = getMovements(self.connection)
        view = BankComparisonView(self.root, lambda: self.connection, lambda: None)
        view.text.insert("1.0", "Date\tDescription\tAmount\n2026-11-25\tEarlier\t-1\n2026-11-27\tLast\t-2")
        view.prepareTable()
        view.table.selection_set("1")
        with patch("showBankComparison.messagebox.showerror") as error:
            view.compare()
        self.assertIn("No selected rows remain", error.call_args.args[1])
        self.assertIsNone(view.review)
        self.assertEqual(getMovements(self.connection), before)

    def testBankComparisonRejectsStaleAndRollsBack(self):
        with self.connection:
            self.connection.execute("INSERT INTO movements (date, type, description, cents, account) VALUES ('2026-04-01', 'Gasto', 'Extra', 100, '')")
        bankRows = [(1, ("2026-04-02", "Ingreso", "New", 200, ""))]
        snapshot, changes = compareBank(self.connection, bankRows, "2026-04-01", "2026-04-30")
        with self.connection:
            self.connection.execute("UPDATE movements SET description = 'Changed' WHERE id = 1")
        with self.assertRaisesRegex(ValueError, "changed"):
            applyBankChanges(self.connection, "2026-04-01", "2026-04-30", snapshot, changes)
        snapshot, changes = compareBank(self.connection, bankRows, "2026-04-01", "2026-04-30")
        with self.connection:
            self.connection.execute("CREATE TRIGGER reject_bank_insert BEFORE INSERT ON movements BEGIN SELECT RAISE(ABORT, 'rejected'); END")
        with self.assertRaisesRegex(sqlite3.IntegrityError, "rejected"):
            applyBankChanges(self.connection, "2026-04-01", "2026-04-30", snapshot, changes)
        self.assertEqual([row[3] for row in getMovements(self.connection)], ["Changed"])

    def testBankComparisonRecognizesUniqueDateDifferences(self):
        with self.connection:
            self.connection.executemany(
                "INSERT INTO movements (date, type, description, cents, account) VALUES (?, ?, ?, ?, ?)",
                (("2026-04-01", "Gasto", "Same", 100, "Old"), ("2026-04-05", "Gasto", "Potential", 200, "Old")),
            )
        bankRows = [(1, ("2026-04-01", "Gasto", "Same", 100, "New")),
                    (2, ("2026-04-20", "Gasto", "Potential", 200, "New"))]
        _, results = compareBank(self.connection, bankRows, "2026-04-01", "2026-04-30")
        self.assertEqual([(action, reference, match) for action, reference, _, match in results],
                         [("Already", 1, 1), ("Already", 2, 2)])
        with self.connection:
            self.connection.execute("INSERT INTO movements (date, type, description, cents, account) VALUES ('2026-04-04', 'Gasto', 'Potential', 200, 'Old')")
        _, results = compareBank(self.connection, bankRows, "2026-04-01", "2026-04-30")
        self.assertTrue(all(match is None for action, _, _, match in results if action != "Already"))
        self.assertEqual([action for action, _, _, _ in results], ["Already", "Add", "Delete", "Delete"])

    def testBankComparisonRecognizesDifferentDescriptions(self):
        with self.connection:
            self.connection.executemany(
                "INSERT INTO movements (date, type, description, cents, account) VALUES (?, ?, ?, ?, ?)",
                (("2026-10-17", "Gasto", "WWW.AMAZON", 5696, "Visa ...7980"),
                 ("2026-10-17", "Gasto", "Vueling Airlines SA GF1PW", 10498, "Visa ...7980"),
                 ("2026-10-03", "Gasto", "METROPOLITAN SPAIN SL", 13500, "Cuenta ...2760"),
                 ("2026-11-05", "Gasto", "METROPOLITAN SPAIN SL", 13500, "Cuenta ...2760"),
                 ("2026-10-11", "Gasto", "WWW.AMAZON", 7892, "Visa ...7980")),
            )
        bankRows = [(1, ("2026-10-17", "Gasto", "WWW.AMAZON*B07BM8OI4", 5696, "Visa ...7980")),
                    (2, ("2026-10-17", "Gasto", "Vueling AirlGF1PWL", 10498, "Visa ...7980")),
                    (3, ("2026-10-03", "Gasto", "METROPOLITAN SPAIN SL", 13500, "Cuenta ...2760")),
                    (4, ("2026-11-03", "Gasto", "METROPOLITAN SPAIN SL", 13500, "Cuenta ...2760")),
                    (5, ("2026-10-11", "Gasto", "WWW.AMAZON* B86FY02W4", 7892, "Visa ...7980"))]
        _, results = compareBank(self.connection, bankRows, "2026-10-01", "2026-11-30")
        self.assertEqual([(action, match) for action, _, _, match in results], [("Already", 1), ("Already", 2), ("Already", 3), ("Already", 4), ("Already", 5)])

        wrongAccount = [(1, ("2026-10-17", "Gasto", "WWW.AMAZON*B07BM8OI4", 5696, "Visa ...8642"))]
        _, results = compareBank(self.connection, wrongAccount, "2026-10-17", "2026-10-17")
        self.assertEqual(results[0][0], "Add")
        wrongReference = [(1, ("2026-10-17", "Gasto", "Vueling AirlXY7PQZ", 10498, "Visa ...7980"))]
        _, results = compareBank(self.connection, wrongReference, "2026-10-17", "2026-10-17")
        self.assertEqual(results[0][0], "Add")
        _, results = compareBank(self.connection, [bankRows[0], bankRows[0]], "2026-10-17", "2026-10-17")
        self.assertEqual([result[0] for result in results[:2]], ["Add", "Add"])

        with self.connection:
            self.connection.execute("INSERT INTO movements (date, type, description, cents, account) VALUES ('2026-10-17', 'Gasto', 'WWW.AMAZON', 5696, 'Visa ...7980')")
        _, results = compareBank(self.connection, bankRows, "2026-10-01", "2026-11-30")
        self.assertEqual([action for action, _, _, _ in results], ["Add", "Already", "Already", "Already", "Already", "Delete", "Delete"])

    def testBankComparisonMatchesUniqueSimilarMovements(self):
        saveMovement(self.connection, "2026-10-15", "Gasto", "CAFETERIA EL PUERTO SL", "24")
        bankRows = [(1, ("2026-10-12", "Gasto", "Cafeteria El Puerto", 2400, ""))]
        _, results = compareBank(self.connection, bankRows, "2026-10-01", "2026-10-31")
        self.assertEqual([(action, match) for action, _, _, match in results], [("Already", 1)])
        view = BankComparisonView(self.root, lambda: self.connection, lambda: None)
        view.excludeLastDay.set(False)
        view.text.insert("1.0", "Date\tDescription\tAmount\n2026-10-12\tCafeteria El Puerto\t-24\n2026-10-20\tAnother\t-2")
        view.prepareTable()
        view.compare()
        self.assertEqual(view.differencesTable.set("0", "action"), "Already")
        self.assertEqual(view.differencesTable.set("0", "planned"), "No")
        self.assertIn("2026-10-15; CAFETERIA EL PUERTO SL", view.differencesTable.set("0", "match"))
        view.window.destroy()

        with self.connection:
            self.connection.execute("INSERT INTO movements (date, type, description, cents) VALUES ('2026-10-14', 'Gasto', 'CAFETERIA EL PUERTO SA', 2400)")
        _, results = compareBank(self.connection, bankRows, "2026-10-01", "2026-10-31")
        self.assertEqual([action for action, _, _, _ in results], ["Add", "Delete", "Delete"])

        distant = [(1, ("2026-10-01", "Gasto", "Cafeteria El Puerto", 2400, ""))]
        _, results = compareBank(self.connection, distant, "2026-10-01", "2026-10-31")
        self.assertEqual([action for action, _, _, _ in results], ["Add", "Delete", "Delete"])

    def testAmbiguousSimilarMovementsAreNotPreselected(self):
        saveMovement(self.connection, "2026-10-15", "Gasto", "CAFETERIA EL PUERTO SL", "24")
        saveMovement(self.connection, "2026-10-14", "Gasto", "CAFETERIA EL PUERTO SA", "24")
        before = getMovements(self.connection)
        view = BankComparisonView(self.root, lambda: self.connection, lambda: None)
        view.excludeLastDay.set(False)
        view.text.insert("1.0", "Date\tDescription\tAmount\n2026-10-12\tCafeteria El Puerto\t-24\n2026-10-20\tAnother\t-2")
        view.prepareTable()
        view.compare()
        self.assertEqual([view.differencesTable.set(str(index), "planned") for index in range(4)], ["No", "Yes", "No", "No"])
        self.assertIn("Possible ambiguous matches: 3 rows not preselected", view.comparisonScope.get())
        self.assertEqual(getMovements(self.connection), before)

    def testComparisonRefundTotals(self):
        with self.connection:
            self.connection.executemany(
                "INSERT INTO movements (date, type, description, cents, account) VALUES (?, ?, ?, ?, ?)",
                (("2026-04-11", "Ingreso", "Refund", 3285, "Old"), ("2026-04-11", "Gasto", "Purchase", 5000, "Old"),
                 ("2026-04-12", "Ingreso", "Salary", 100000, "Old")),
            )
        before = getMovements(self.connection)
        view = BankComparisonView(self.root, lambda: self.connection, lambda: None)
        view.excludeLastDay.set(False)
        view.text.insert("1.0", "Date\tDescription\tAmount\tAccount\n2026-04-10\tRefund\t32,85\tVisa ...1234\n2026-04-11\tPurchase\t-50\tVisa ...1234\n2026-04-12\tSalary\t1000\tAccount\n2026-04-12\tNew refund\t7\tVisa ...1234")
        view.prepareTable()
        view.compare()
        self.assertEqual([action for action, _, _, _ in view.differences], ["Already", "Already", "Already", "Add"])
        self.assertIn("2026-04-11", view.differencesTable.set("0", "match"))
        self.assertEqual([view.comparisonValues[(name, "bank")].get() for name in ("Income", "Expenses")], ["1000,00 €", "10,15 €"])
        self.assertEqual([view.comparisonValues[(name, "database")].get() for name in ("Income", "Expenses")], ["1000,00 €", "17,15 €"])
        self.assertEqual(view.comparisonValues[("Expenses", "applied")].get(), "0,00 €")
        self.assertEqual(view.differencesTable.set("0", "type"), "Refund")
        self.assertEqual(view.differencesTable.set("3", "type"), "Refund")
        view.differencesTable.selection_set("3")
        view.setApply(False)
        self.assertEqual(view.comparisonValues[("Expenses", "applied")].get(), "-7,00 €")
        view.incomeOption.invoke()
        self.assertEqual([view.comparisonValues[(name, "bank")].get() for name in ("Income", "Expenses")], ["1039,85 €", "50,00 €"])
        self.assertEqual(view.differencesTable.set("0", "type"), "Income")
        self.assertEqual([action for action, _, _, _ in view.differences], ["Already", "Already", "Already", "Add"])
        self.assertEqual(view.comparisonValues[("Income", "applied")].get(), "7,00 €")
        view.refundOption.invoke()
        self.assertEqual(view.comparisonValues[("Expenses", "bank")].get(), "10,15 €")
        view.setApply(True)
        self.assertEqual(view.comparisonValues[("Expenses", "applied")].get(), "0,00 €")
        self.assertEqual(getMovements(self.connection), before)

    def testAppliedDifferenceReclassifiesRefundAfterDeletion(self):
        saveMovement(self.connection, "2026-04-10", "Ingreso", "Refund", "32,85")
        with self.connection:
            self.connection.execute("UPDATE movements SET account = 'Visa' WHERE id = 1")
        view = BankComparisonView(self.root, lambda: self.connection, lambda: None)
        view.excludeLastDay.set(False)
        view.text.insert("1.0", "Date\tDescription\tAmount\n2026-04-10\tRefund\t32,85")
        view.prepareTable()
        view.compare()
        self.assertEqual(view.comparisonValues[("Expenses", "bank")].get(), "-32,85 €")
        view.differencesTable.selection_set("0")
        view.setAction("Delete")
        view.setApply(True)
        self.assertEqual(view.comparisonValues[("Income", "applied")].get(), "32,85 €")
        self.assertEqual(view.comparisonValues[("Expenses", "applied")].get(), "0,00 €")
        with patch("showBankComparison.messagebox.askyesno", return_value=True), patch("showBankComparison.messagebox.showinfo"):
            view.acceptChanges()
        self.assertEqual(getMovements(self.connection), [])
        snapshot, differences = compareBank(self.connection, view.bankRows, "2026-04-10", "2026-04-10")
        bankIncome, bankExpenses, dbIncome, dbExpenses, _, _ = comparisonTotals(view.bankRows, snapshot, differences, True)
        self.assertEqual([bankIncome - dbIncome, bankExpenses - dbExpenses], [3285, 0])

    def testSelectedTotalsInMovementsAndComparison(self):
        saveMovement(self.connection, "2026-04-02", "Gasto", "Coffee", "10")
        saveMovement(self.connection, "2026-04-03", "Ingreso", "Salary", "2,50")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        self.root.geometry("720x440")
        self.root.deiconify()
        app.table.selection_set("1", "2")
        self.root.update()
        self.assertIn("Selected: 2  |  Sum: -7,50 €", app.tableFilter.selectionSummary.get())
        label = next(child for child in app.buttons.winfo_children()
                     if isinstance(child, ttk.Label)
                     and child.cget("textvariable") == str(app.tableFilter.compactSummary))
        self.assertFalse(app.tableFilter.controls.winfo_ismapped())
        item = "1"
        app.table.xview_moveto(1)
        self.root.update()
        app.tableFilter.toggleCell(item, "amount")
        self.assertIn("Selected: 1  |  Sum: -10,00 €", app.tableFilter.selectionSummary.get())
        app.tableFilter.toggleColumn("amount")
        self.assertIn("Selected: 2  |  Sum: -7,50 €", app.tableFilter.selectionSummary.get())
        app.tabs.select(app.monthlyFrame)
        self.root.update()
        self.assertFalse(app.tableFilter.selectedCells)
        self.assertFalse(any(border.winfo_ismapped() for border in app.tableFilter.selectionBorders))
        app.tabs.select(0)
        self.root.update()
        app.table.selection_set("1", "2")
        app.tableFilter.updateSelectionSummary()
        self.assertEqual(label.master, app.buttons)
        app.tableFilter.text.set("Coffee")
        self.root.update()
        self.assertIn("Selected: 1  |  Sum: -10,00 €", app.tableFilter.selectionSummary.get())

        view = BankComparisonView(self.root, lambda: self.connection, lambda: None)
        view.excludeLastDay.set(False)
        view.text.insert("1.0", "Date\tDescription\tAmount\n2026-04-02\tCoffee\t-10\n2026-04-03\tSalary\t2,50\n2026-04-04\tInvalid\tbad")
        view.prepareTable()
        self.root.update()
        self.assertIn("Selected: 3  |  Excluded: 1  |  Sum: -7,50 €",
                      view.tableFilter.selectionSummary.get())
        view.table.selection_remove("2")
        self.root.update()
        self.assertIn("Selected: 2  |  Sum: -7,50 €",
                      view.tableFilter.selectionSummary.get())
        view.fields["amount"].current(0)
        view.tableFilter.updateSummary()
        self.assertIn("Selected: 2", view.tableFilter.selectionSummary.get())
        view.fields["amount"].current(3)
        view.tableFilter.updateSummary()
        view.compare()
        view.differencesTable.selection_set("0", "1")
        self.root.update()
        self.assertIn("Selected: 2  |  Sum: -7,50 €",
                      view.differencesFilter.selectionSummary.get())
        view.differencesFilter.text.set("Coffee")
        self.root.update()
        self.assertIn("Selected: 1  |  Sum: -10,00 €",
                      view.differencesFilter.selectionSummary.get())

        saveMovement(self.connection, "2026-04-02", "Gasto", "Coffee", "10")
        app.refresh()
        app.openDuplicates()
        self.root.update()
        self.assertFalse(app.duplicatesTable.tableFilter.controls.winfo_ismapped())
        self.assertEqual(label.cget("textvariable"), str(app.tableFilter.compactSummary))
        app.duplicatesTable.selection_set(app.duplicatesTable.get_children())
        self.root.update()
        self.assertIn("Selected: 1  |  Sum: -10,00 €",
                      app.duplicatesTable.tableFilter.selectionSummary.get())
        app.tabs.select(0)
        self.root.update()
        self.assertEqual(label.cget("textvariable"), str(app.tableFilter.compactSummary))

    def testComparisonColumnsFitWindow(self):
        view = BankComparisonView(self.root, lambda: self.connection, lambda: None)
        view.excludeLastDay.set(False)
        view.text.insert("1.0", "Date\tDescription\tAmount\tAccount\n2026-04-02\t" + "Long description " * 15 + "\t-10\tBank account ...1234")
        view.prepareTable()
        view.compare()
        self.root.deiconify()
        view.window.geometry("720x440")
        self.root.update()
        self.assertEqual(view.differencesTable.xview(), (0.0, 1.0))
        buttons = next(child for child in view.differencesTable.master.master.winfo_children()
                       if isinstance(child, ttk.Frame) and any(isinstance(button, ttk.Button) and button.cget("text") == "Accept changes..." for button in child.winfo_children()))
        self.assertGreaterEqual(buttons.winfo_height(), buttons.winfo_reqheight())
        applied = next(label for frame in view.differencesTable.master.master.winfo_children()
                       if isinstance(frame, ttk.Frame) for label in frame.winfo_children()
                       if isinstance(label, ttk.Label) and label.cget("text") == "Difference Applied")
        self.assertTrue(applied.winfo_ismapped())
        self.assertGreaterEqual(applied.winfo_width(), applied.winfo_reqwidth())
        self.assertLessEqual(applied.winfo_rootx() + applied.winfo_width(),
                             view.differencesTable.master.master.winfo_rootx() + view.differencesTable.master.master.winfo_width())
        view.window.geometry("940x570")
        self.root.update()
        view.window.geometry("720x440")
        self.root.update()
        self.assertEqual(view.differencesTable.xview(), (0.0, 1.0))

    def testAutomaticBankTableAndDates(self):
        view = BankComparisonView(self.root, lambda: self.connection, lambda: None)
        view.excludeLastDay.set(False)
        view.text.insert("1.0", "jue 19 nov\tCoffee\tCard ...1234\t-10\nhoy 27 nov\tSalary\tAccount ...5678\t+100")
        with patch("parseBankDate.date", wraps=date) as clock:
            clock.today.return_value = date(2026, 11, 27)
            view.detectPastedHeaders()
            self.assertFalse(view.hasHeaders.get())
            view.prepareTable()
            self.assertFalse(view.hasHeaders.get())
            self.assertEqual([view.fields[key].current() for key in ("date", "description", "account", "amount")], [1, 2, 3, 4])
            self.assertEqual([view.table.set(item, "0") for item in view.table.get_children()], ["2026-11-19", "2026-11-27"])
            view.compare()
            self.assertIn("2026-11-19 to 2026-11-27", view.comparisonSummary.get())
            self.assertEqual([movement[0] for _, _, movement, _ in view.differences], ["2026-11-19", "2026-11-27"])
            view.hasHeaders.set(True)
            view.prepareTable()
            self.assertTrue(view.hasHeaders.get())
            self.assertEqual(view.rowNumbers, [2])
        self.assertEqual(getMovements(self.connection), [])

    def testGenericImport(self):
        updates = []
        view = GenericView(self.root, lambda: self.connection, lambda: updates.append(True))
        view.text.insert("1.0", "Fecha\tConcepto\tCuenta\tImporte\n19 nov 2006\tCompra\tBanco\t-12,50\n20/11/2006\tIngreso\tBanco\t100,00")
        view.prepareTable()
        self.assertEqual(set(view.table.selection()), {"0", "1"})
        self.assertEqual([view.fields[key].current() for key in ("date", "description", "amount", "account")], [1, 2, 4, 3])
        buttons = view.frame.winfo_children()[-1].winfo_children()
        self.assertEqual(
            [button.cget("text") for button in buttons], ["Import"])
        self.assertTrue(any(
            isinstance(child, ttk.Button)
            and child.cget("text") == "Select all"
            for child in view.tableFilter.controls.winfo_children()))
        view.table.selection_set("0")
        with patch("showImport.messagebox.showinfo"):
            buttons[-1].invoke()
        self.assertEqual(getMovements(self.connection)[0][1:], ("2006-11-19", "Gasto", "Compra", 1250, "Banco"))
        self.assertEqual(len(updates), 1)
        self.assertFalse(view.window.winfo_exists())
        view = GenericView(self.root, lambda: self.connection, lambda: None)
        view.text.insert("1.0", "Fecha\tConcepto\tCuenta\tImporte\n19 nov 2006\tCompra\tBanco\t-12,50")
        view.prepareTable()
        view.text.insert("end", "\n21/11/2006\tCambio\tBanco\t-1")
        with patch("showImport.messagebox.showerror") as error:
            view.importSelected()
        self.assertEqual(error.call_args.args[0], "Table not updated")
        self.assertEqual(len(getMovements(self.connection)), 1)

    def testImportRefreshOpensDuplicatesWhenFound(self):
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Repeated purchase", "10")
        saveMovement(
            self.connection, "2026-12-03", "Gasto",
            "Repeated purchase", "10")
        app = Application(self.root, self.connection)
        with patch.object(app, "openDuplicates") as openDuplicates:
            app.refreshAfterImport()
            self.root.update()
        openDuplicates.assert_called_once_with(allDates=True)
        with self.connection:
            self.connection.execute("UPDATE movements SET duplicateAccepted = 1")
        with patch.object(app, "openDuplicates") as openDuplicates:
            app.refreshAfterImport()
            self.root.update()
        openDuplicates.assert_not_called()

    def testImportOpensDuplicatesAfterClosingPreviewOutsideSelectedPeriod(self):
        saveMovement(self.connection, "2006-11-19", "Gasto", "Repeated purchase", "10")
        app = Application(self.root, self.connection)
        app.periodStart.set("2026-01-01")
        app.periodEnd.set("2026-12-31")
        self.assertTrue(app.applyPeriod())
        view = GenericView(self.root, lambda: self.connection, app.refreshAfterImport)
        view.text.insert("1.0", "Date\tDescription\tAmount\n2006-11-19\tRepeated purchase\t-10")
        view.prepareTable()
        with patch("showImport.messagebox.showinfo") as info:
            info.side_effect = lambda *args, **kwargs: self.assertEqual(app.duplicatesWindow.state(), "withdrawn")
            view.importSelected()
        self.root.update()
        self.assertFalse(view.window.winfo_exists())
        self.assertNotEqual(app.duplicatesWindow.state(), "withdrawn")
        self.assertEqual(app.duplicatesTable.tableFilter.items, ["local:2"])
        self.assertEqual(app.period, ("2026-01-01", "2026-12-31"))
        app.refresh()
        self.assertEqual(app.duplicatesTable.tableFilter.items, ["local:2"])
        app.closeDuplicates()
        app.openDuplicates()
        self.assertEqual(app.duplicatesTable.tableFilter.items, [])

    def testImportPreviewFitsLongValues(self):
        view = GenericView(self.root, lambda: self.connection, lambda: None)
        description = "A long description " * 20
        account = "An account name " * 20
        view.text.insert("1.0", f"Date\tDescription\tAmount\tAccount\n19 nov 2006\t{description}\t-1\t{account}")
        view.prepareTable()
        self.root.deiconify()
        self.root.update()
        cellFont = font.Font(root=view.window, font=ttk.Style(view.window).lookup("Treeview", "font"))
        for column, value in (("1", description), ("3", account)):
            self.assertGreaterEqual(view.table.column(column, "width"), cellFont.measure(value) + 20)
        self.assertLess(view.table.xview()[1], 1)
        view.tableFilter.text.set("account name")
        self.assertEqual(view.table.get_children(), ("0",))

    def testManualColumnsWithoutHeaders(self):
        view = GenericView(self.root, lambda: self.connection, lambda: None)
        view.text.insert("1.0", "19 nov 2006\tCompra\t-12,50")
        view.hasHeaders.set(False)
        view.prepareTable()
        self.assertEqual(view.rowNumbers, [1])
        for key, index in (("date", 1), ("description", 2), ("amount", 3)):
            view.fields[key].current(index)
        view.selectAll()
        view.hasHeaders.set(True)
        with patch("showImport.messagebox.showerror") as error:
            view.importSelected()
        self.assertEqual(error.call_args.args[0], "Table not updated")
        view.hasHeaders.set(False)
        with patch("showImport.messagebox.showinfo"):
            view.importSelected()
        self.assertEqual(len(getMovements(self.connection)), 1)

    def testInferredHeaders(self):
        view = GenericView(self.root, lambda: self.connection, lambda: None)
        view.text.insert("1.0", "Día\tTexto\tTotal\n19 nov 2006\tCompra\t-12,50")
        view.prepareTable()
        self.assertEqual(view.rowNumbers, [2])
        for key, index in (("date", 1), ("description", 2), ("amount", 3)):
            self.assertEqual(view.fields[key].current(), index)
        view.selectAll()
        with patch("showImport.messagebox.showinfo"):
            view.importSelected()
        self.assertEqual(getMovements(self.connection)[0][1:5], ("2006-11-19", "Gasto", "Compra", 1250))

    def testClearGenericImport(self):
        view = GenericView(self.root, lambda: self.connection, lambda: None)
        view.text.insert("1.0", "Fecha\tConcepto\tImporte\n19 nov 2006\tCompra\t-1\n19 nov 2006\tCompra\t-1")
        view.prepareTable()
        view.selectAll()
        view.tableFilter.text.set("Compra")
        view.hasHeaders.set(False)
        buttons = next(child for child in view.text.master.winfo_children() if isinstance(child, tk.ttk.Frame))
        clear = next(child for child in buttons.winfo_children() if isinstance(child, tk.ttk.Button) and child.cget("text") == "Clear")
        clear.invoke()
        self.assertEqual(view.text.get("1.0", "end-1c"), "")
        self.assertEqual(view.table.get_children(), ())
        self.assertEqual(view.tableFilter.items, [])
        self.assertEqual(view.tableFilter.text.get(), "")
        self.assertTrue(view.hasHeaders.get())
        self.assertIsNone(view.loadedSource)
        self.assertEqual(view.rows, [])
        self.assertEqual(view.table["columns"], ())
        self.assertEqual([field.get() for field in view.fields.values()], ["", "", "", ""])
        view.text.insert("1.0", "Fecha\tConcepto\tImporte\n20 nov 2006\tOtra\t-2")
        view.prepareTable()
        view.selectAll()
        with patch("showImport.messagebox.showinfo"):
            view.importSelected()
        self.assertEqual([row[3] for row in getMovements(self.connection)], ["Otra"])


    def testSheetUsesSharedPreview(self):
        view = SheetView(self.root, lambda: self.connection, lambda: None)
        view.sheetId = "example"
        view.sheetTab.set("BANCO")
        with patch("readSheet.readSheet", return_value=[["Fecha", "Concepto", "Importe"], ["19 nov 2006", "Compra", "-12,50"]]):
            view.loadSheet()
        self.assertEqual(view.rowNumbers, [2])
        self.assertEqual([view.fields[key].current() for key in ("date", "description", "amount")], [1, 2, 3])
        view.selectAll()
        with patch("showImport.messagebox.showinfo"):
            view.importSelected()
        self.assertEqual(len(getMovements(self.connection)), 1)

    def testReviewZeroAmount(self):
        view = GenericView(self.root, lambda: self.connection, lambda: None)
        lines = ["Fecha\tConcepto\tImporte\tTipo"]
        lines.extend(f"19 nov 2006\tCompra {index}\t-1\tGASTO" for index in range(1, 1160))
        lines.append("20 nov 2006\tSin importe\t0,00\tINGRESO")
        lines.append("21 nov 2006\tSin importe vacío\t \tGASTO")
        lines.append("21 nov 2006\tÚltima\t-2\tGASTO")
        view.text.insert("1.0", "\n".join(lines))
        view.prepareTable()
        view.selectAll()
        with patch("showImport.showInvalidRow") as review, patch("showImport.messagebox.showinfo") as info:
            view.importSelected()
        review.assert_not_called()
        self.assertIn("Empty amounts skipped: 1", info.call_args.args[1])
        movements = getMovements(self.connection)
        self.assertEqual(len(movements), 1161)
        self.assertIn(("2006-11-20", "Ingreso", "Sin importe", 0, ""), [movement[1:] for movement in movements])

    def testCorrectSkipCancel(self):
        view = GenericView(self.root, lambda: self.connection, lambda: None)
        view.text.insert("1.0", "Fecha\tConcepto\tImporte\nmal\tPrimera\t-1\nmal\tSegunda\t-2\n21 nov 2006\tTercera\t-3")
        view.prepareTable()
        view.selectAll()
        corrected = (2, "19 nov 2006", "Primera", "-1", "")
        with patch("showImport.showInvalidRow", side_effect=[("accept", corrected, None), ("cancel", None, None)]):
            view.importSelected()
        self.assertEqual(getMovements(self.connection), [])
        self.assertEqual(len(view.table.selection()), 3)
        with patch("showImport.showInvalidRow", side_effect=[("accept", corrected, None), ("skip", None, None)]), patch("showImport.messagebox.showinfo"):
            view.importSelected()
        self.assertEqual([row[3] for row in getMovements(self.connection)], ["Tercera", "Primera"])

    def testInvalidRowShowsProgress(self):
        dialog = InvalidRowView(
            self.root, (42, "mal", "Compra", "1", ""), [],
            [], "Invalid", 3, 8)
        self.assertEqual(
            dialog.window.title(),
            "Invalid 3 of 8 · row 42")
        dialog.cancel()

    def testRejectIncorrectReview(self):
        row = (5, "mal", "Compra", "0", "")
        dialog = InvalidRowView(self.root, row, ["Fecha", "Concepto", "Importe"], row[1:4], "Error")
        dialog.accept()
        self.assertIn("Row 5", dialog.error.get())
        self.assertTrue(dialog.window.winfo_exists())
        dialog.fields[0].delete(0, "end")
        dialog.fields[0].insert(0, "19 nov 2006")
        dialog.accept()
        self.assertEqual(dialog.result, ("accept", (5, "19 nov 2006", "Compra", "0", ""), "Gasto"))

    def testPrefillZeroTypeFromSource(self):
        row = (5, "19 nov 2006", "Compra", "0", "")
        dialog = InvalidRowView(self.root, row, ["Fecha", "Concepte", "Importe", "Tipo"], ["19 nov 2006", "Compra", "0", "INGRESO"], "Error")
        self.assertEqual(dialog.zeroType, "Ingreso")
        dialog.accept()
        self.assertEqual(dialog.result, ("accept", row, "Ingreso"))


    def testSkipEmptyAmounts(self):
        view = GenericView(self.root, lambda: self.connection, lambda: None)
        view.text.insert("1.0", "Fecha\tConcepto\tImporte\nmal\tVacío\t \n19 nov 2006\tCero\t-0,00")
        view.prepareTable()
        view.selectAll()
        with patch("showImport.showInvalidRow") as review, patch("showImport.messagebox.showinfo") as info:
            view.importSelected()
        review.assert_not_called()
        self.assertIn("Empty amounts skipped: 1", info.call_args.args[1])
        self.assertEqual(getMovements(self.connection)[0][1:], ("2006-11-19", "Gasto", "Cero", 0, ""))


    def testAllEmptyAmounts(self):
        view = GenericView(self.root, lambda: self.connection, lambda: None)
        view.text.insert("1.0", "Fecha\tConcepto\tImporte\n19 nov 2006\tUno\t ")
        view.prepareTable()
        view.selectAll()
        with patch("showImport.messagebox.showinfo") as info, patch("showImport.showInvalidRow") as review:
            view.importSelected()
        review.assert_not_called()
        self.assertIn("empty amounts skipped: 1", info.call_args.args[1])
        self.assertEqual(getMovements(self.connection), [])

    def testFindDuplicatesUsesActiveDatabase(self):
        for _ in range(2):
            saveMovement(self.connection, "2024-01-01", "Gasto", "First", "1")
        app = Application(self.root, self.connection, multiDatabase=True)
        app.setRecentPeriod(0)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "second.sqlite3"
            connection = openDatabase(path)
            for _ in range(2):
                saveMovement(connection, "2024-01-01", "Gasto", "Second", "2")
            with patch("Expenses.rememberDatabase"):
                second = app.addDatabaseTab(connection, path)
            second.setRecentPeriod(0)
            self.root.deiconify()
            self.root.update()
            tools = second.menu.nametowidget(second.menu.entrycget("Tools", "menu"))
            tools.invoke("Find duplicates...")
            self.root.update()
            self.assertNotIn(str(second.duplicatesFrame), second.tabs.tabs())
            self.assertEqual(second.duplicatesWindow.state(), "normal")
            self.assertIn(str(path), second.duplicatesDatabaseLabel.get())
            self.assertEqual(second.duplicatesTable.set("local:2", "description"), "Second")
            second.table.selection_set("1")
            second.duplicatesTable.selection_set("local:2")
            controls = second.duplicatesFrame.winfo_children()[1]
            button = next(child for child in controls.winfo_children()
                          if isinstance(child, ttk.Button) and child.cget("text") == "Accept selected")
            button.invoke()
            self.assertEqual(getAcceptedDuplicates(connection), {2})
            self.assertEqual(getAcceptedDuplicates(self.connection), set())
            second.closeDuplicates()
            self.assertEqual(second.duplicatesWindow.state(), "withdrawn")
            app.databaseTabs.select(app.contentWindow)
            self.root.update()
            app.openDuplicates()
            self.root.update()
            self.assertIn("unsaved", app.duplicatesDatabaseLabel.get())
            self.assertEqual(app.duplicatesTable.set("local:2", "description"), "First")
            app.table.selection_set("1")
            app.duplicatesTable.selection_set("local:2")
            controls = app.duplicatesFrame.winfo_children()[1]
            button = next(child for child in controls.winfo_children()
                          if isinstance(child, ttk.Button) and child.cget("text") == "Delete selected")
            with patch("Expenses.messagebox.askyesno", return_value=True):
                button.invoke()
            self.assertEqual([row[0] for row in getMovements(self.connection)], [1])
            self.assertEqual(len(getMovements(connection)), 2)
            app.closeDuplicates()
            app.openDuplicates()
            self.root.update()
            self.assertEqual(app.duplicatesTable.get_children(), ())
            connection.close()

    def testMainDuplicateDeletion(self):
        saveMovement(self.connection, "2006-11-19", "Gasto", "Compra", "1")
        saveMovement(self.connection, "2006-11-19", "Gasto", "Compra", "1")
        saveMovement(self.connection, "2006-11-19", "Gasto", "Otra", "1")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        self.assertEqual(set(app.duplicatesTable.get_children()), {"local:2"})
        app.openDuplicates()
        app.duplicatesTable.selection_set("local:2")
        with patch("Expenses.messagebox.askyesno", return_value=True):
            app.deleteMovement(app.duplicatesTable)
        self.assertEqual(len(getMovements(self.connection)), 2)
        self.assertEqual(app.duplicatesTable.get_children(), ())
        self.assertEqual(app.duplicatesWindow.state(), "withdrawn")

    def testAcceptDuplicateInMain(self):
        saveMovement(self.connection, "2006-11-19", "Gasto", "Compra", "1")
        saveMovement(self.connection, "2006-11-19", "Gasto", "Compra", "1")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        app.openDuplicates()
        app.duplicatesTable.selection_set("local:2")
        app.acceptDuplicates(app.duplicatesTable)
        self.assertEqual(getAcceptedDuplicates(self.connection), {2})
        self.assertEqual(app.duplicatesTable.get_children(), ())
        app.showAccepted.set(True)
        app.refresh()
        self.assertEqual(app.duplicatesTable.get_children(), ("local:2",))
        app.showAccepted.set(False)
        app.refresh()
        self.assertEqual(app.duplicatesTable.get_children(), ())
        saveMovement(self.connection, "2006-11-19", "Gasto", "Compra", "1")
        app.refresh()
        self.assertEqual(set(app.duplicatesTable.get_children()), {"local:3"})

    def testDoubleClickDuplicateAcceptedTogglesState(self):
        saveMovement(
            self.connection, "2006-11-19", "Gasto", "Compra", "1")
        saveMovement(
            self.connection, "2006-11-19", "Gasto", "Compra", "1")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        app.showAccepted.set(True)
        app.refresh()
        table = app.duplicatesTable
        event = Mock(widget=table, x=1, y=1)
        with patch.object(
                table, "identify_region", return_value="cell"), patch.object(
                table, "identify_column", return_value="#10"), patch.object(
                table, "column", return_value="accepted"), patch.object(
                table, "identify_row", return_value="local:2"):
            app.toggleDuplicateAccepted(event)
        self.assertEqual(getAcceptedDuplicates(self.connection), {2})
        self.assertEqual(table.set("local:2", "accepted"), "Yes")
        with patch.object(
                table, "identify_region", return_value="cell"), patch.object(
                table, "identify_column", return_value="#10"), patch.object(
                table, "column", return_value="accepted"), patch.object(
                table, "identify_row", return_value="local:2"):
            app.toggleDuplicateAccepted(event)
        self.assertEqual(getAcceptedDuplicates(self.connection), set())
        self.assertEqual(table.set("local:2", "accepted"), "No")

    def testDuplicateOrderAndColorsFollowAcceptance(self):
        for day, description in (("20", "Later"), ("20", "Later"), ("19", "Earlier"), ("19", "Earlier")):
            saveMovement(self.connection, f"2006-11-{day}", "Gasto", description, "1")
        acceptDuplicates(self.connection, [2])
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        app.showAccepted.set(True)
        app.refresh()
        table = app.duplicatesTable
        self.assertEqual(table.get_children(), ("local:2", "local:4"))
        self.assertIn("accepted", table.item("local:2", "tags"))
        self.assertIn("unaccepted", table.item("local:4", "tags"))
        self.assertEqual(str(table.tag_configure("unaccepted", "background")), "#fbe1e1")
        self.assertEqual(str(table.tag_configure("accepted", "background")), "#ddf3dd")
        table.tableFilter.text.set("Later")
        table.tableFilter.text.set("")
        self.assertEqual(table.get_children(), ("local:2", "local:4"))
        app.openDuplicates()
        table.selection_set("local:4")
        app.acceptDuplicates(table)
        table.selection_set("local:2")
        app.rejectDuplicates(table)
        self.assertEqual(table.get_children(), ("local:2", "local:4"))
        self.assertEqual([table.set(item, "accepted") for item in table.get_children()], ["No", "Yes"])
        self.assertIn("unaccepted", table.item("local:2", "tags"))
        self.assertIn("accepted", table.item("local:4", "tags"))





    def testFindAllDuplicatesFromTools(self):
        for index in range(3):
            saveMovement(self.connection, "2006-11-19", "Gasto", "Compra", "1")
        acceptDuplicates(self.connection, [2, 3])
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        self.assertFalse(app.showAccepted.get())
        self.assertEqual(app.duplicatesTable.get_children(), ())
        app.findAllDuplicates()
        self.assertEqual(set(app.duplicatesTable.get_children()), {"local:2", "local:3"})
        self.assertEqual(app.duplicatesTable.set("local:2", "accepted"), "Yes")
        app.duplicatesTable.selection_set("local:2", "local:3")
        app.rejectDuplicates(app.duplicatesTable)
        self.assertEqual(getAcceptedDuplicates(self.connection), set())
        self.assertEqual(app.duplicatesTable.set("local:2", "accepted"), "No")
        app.duplicatesTable.selection_set("local:2", "local:3")
        app.acceptDuplicates(app.duplicatesTable)
        self.assertEqual(getAcceptedDuplicates(self.connection), {2, 3})
        app.tabs.select(0)
        saveMovement(self.connection, "2006-11-19", "Gasto", "Compra", "1")
        app.openDuplicates()
        app.refresh()
        self.root.update()
        self.assertEqual(set(app.duplicatesTable.get_children()), {"local:2", "local:3", "local:4"})

    def testAcceptOrRejectFromMovements(self):
        saveMovement(self.connection, "2006-11-19", "Gasto", "Compra", "1")
        saveMovement(self.connection, "2006-11-20", "Gasto", "Otro", "2")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        app.table.selection_set("1", "2")
        app.acceptDuplicates()
        self.assertEqual(getAcceptedDuplicates(self.connection), {1, 2})
        self.assertEqual(app.table.set("1", "accepted"), "Yes")
        app.table.selection_set("1", "2")
        app.rejectDuplicates()
        self.assertEqual(getAcceptedDuplicates(self.connection), set())
        self.assertEqual(app.table.set("1", "accepted"), "No")


    def testFilterSortAllTables(self):
        for description, amount, day in (("Tienda", "10", "20"), ("Tienda", "2", "19"), ("Tienda", "2", "19")):
            saveMovement(self.connection, f"2006-11-{day}", "Gasto", description, amount)
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        app.tableFilter.text.set("10,00")
        self.assertEqual(app.table.get_children(), ("1",))
        app.tableFilter.text.set("")
        app.tableFilter.sort("amount")
        self.assertEqual([app.table.set(item, "amount") for item in app.table.get_children()], ["2,00 €", "2,00 €", "10,00 €"])
        app.tableFilter.sort("amount")
        self.assertEqual(app.table.set(app.table.get_children()[0], "amount"), "10,00 €")
        app.duplicatesTable.tableFilter.text.set("database #2")
        self.assertEqual(app.duplicatesTable.get_children(), ("local:3",))
        app.duplicatesTable.tableFilter.text.set("")
        app.duplicatesTable.tableFilter.sort("date")
        self.assertEqual(len(app.duplicatesTable.get_children()), 1)

        view = GenericView(self.root, lambda: self.connection, lambda: None)
        view.text.insert("1.0", "Fecha\tConcepto\tImporte\n20/11/2006\tTienda\t-10\n19/11/2006\tTienda\t-2\n19/11/2006\tTienda\t-2")
        view.prepareTable()
        view.tableFilter.sort("0")
        self.assertEqual(view.table.get_children(), ("1", "2", "0"))
        view.tableFilter.text.set("-10")
        self.assertEqual(view.table.get_children(), ("0",))
        view.tableFilter.text.set("")

    def testHeaderStaysDatabaseScopedAcrossTableAndChartTabs(self):
        saveMovement(self.connection, "2024-01-01", "Ingreso", "Income", "100")
        saveMovement(self.connection, "2024-01-02", "Gasto", "Shop", "30")
        saveMovement(self.connection, "2024-01-03", "Ahorro", "Savings", "20")
        saveProject(self.connection, "Roof")
        saveProduct(self.connection, "Paint", "units", "10")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        self.root.update()
        self.assertIn("Income: 100,00 €", app.summary.get())
        self.assertIn("Expenses: 30,00 €", app.summary.get())
        self.assertIn("Profit: 70,00 €", app.summary.get())
        self.assertIn("Current: 50,00 €", app.summary.get())
        self.assertIn("(database)", app.summary.get())
        self.assertIn("Period | Income:", app.summary.get())
        self.assertEqual(app.summaryLabel.cget("text"), "Movements: 3")
        app.tabs.select(app.projectsFrame)
        self.root.update()
        self.assertEqual(app.summaryLabel.cget("text"), "Movements: 3")
        self.assertIn("Income: 100,00 €", app.summary.get())
        self.assertIn("Items: 1  |  Shown: 1", app.projectBudgets.tableFilter.compactSummary.get())
        app.tabs.select(app.productsFrame)
        self.root.update()
        self.assertEqual(app.summaryLabel.cget("text"), "Movements: 3")
        app.productsView.table.selection_set("__new")
        self.root.update()
        self.assertIn("Selected: 0", app.productsView.tableFilter.selectedSummary.get())
        product = next(item for item in app.productsView.table.get_children() if item != "__new")
        app.productsView.table.selection_set(product)
        self.root.update()
        self.assertIn("Selected: 1", app.productsView.tableFilter.compactSummary.get())
        app.productsView.tableFilter.text.set("missing")
        self.assertIn("Items: 1  |  Shown: 0", app.productsView.tableFilter.compactSummary.get())
        self.assertEqual(app.summaryLabel.cget("text"), "Movements: 3")
        app.monthlyTabs.select(app.monthlyChart)
        self.root.update()
        self.assertEqual(app.summaryLabel.cget("text"), "Movements: 3")
        app.monthlyTabs.select(app.catalogCharts["Suppliers"])
        self.root.update()
        self.assertEqual(app.tabs.select(), str(app.suppliersFrame))
        self.assertEqual(app.summaryLabel.cget("text"), "Movements: 3")
        app.monthlyTabs.select(app.projectChart)
        self.root.update()
        self.assertEqual(app.tabs.select(), str(app.projectsFrame))
        self.assertEqual(app.summaryLabel.cget("text"), "Movements: 3")
        app.tabs.select(app.listFrame)
        self.root.update()
        self.assertEqual(app.summaryLabel.cget("text"), "Movements: 3")

    def testProjectMaterialTableShowsItsOwnFilterSummary(self):
        projectId = saveProject(self.connection, "Roof")
        saveMaterial(self.connection, projectId, "Tiles")
        app = Application(self.root, self.connection)
        app.openProjectMaterial(projectId)
        self.root.update()
        view = app.projectMaterialTabs[projectId][1]
        self.assertEqual(app.summaryLabel.cget("text"), "Movements: 0")
        self.assertIn("Items: 1  |  Shown: 1", view.tableFilter.compactSummary.get())
        view.tableFilter.text.set("missing")
        self.assertIn("Items: 1  |  Shown: 0", view.tableFilter.compactSummary.get())
        self.assertEqual(app.summaryLabel.cget("text"), "Movements: 0")

    def testHeaderShowsActiveMonthlyRowsWithPeriodTotals(self):
        saveMovement(self.connection, "2024-01-01", "Ingreso", "Income", "10")
        saveMovement(self.connection, "2024-02-01", "Gasto", "Expense", "4")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        app.selectMonthlyMonth("2024-01")
        self.root.update()
        tableFilter = app.monthlyTable.tableFilter
        self.assertEqual(app.summaryLabel.cget("text"), "Movements: 2")
        self.assertIn("Income: 10,00 €", app.summary.get())
        self.assertIn("Expenses: 4,00 €", app.summary.get())
        app.tabs.select(app.monthlyFrame)
        self.root.update()
        tableFilter = app.monthlyTable.tableFilter
        self.assertEqual(app.summaryLabel.cget("text"), "Movements: 2")

    def testVisibleTotals(self):
        for description, amount in (("Shop", "2"), ("Shop", "2"), ("Other", "5")):
            saveMovement(self.connection, "2006-11-19", "Gasto", description, amount)
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        for table, tableFilter in ((app.table, app.tableFilter), (app.duplicatesTable, app.duplicatesTable.tableFilter)):
            labels = [child for child in table.master.master.winfo_children() if isinstance(child, tk.ttk.Label)]
            self.assertFalse(any(label.cget("textvariable") == str(tableFilter.summary) for label in labels))
        self.assertIn("Movements: 3", app.summary.get())
        self.assertIn("Expenses: 9,00 €", app.summary.get())
        app.tableFilter.text.set("Shop")
        app.table.selection_set(app.table.get_children()[0])
        self.root.update()
        self.assertIn("Shown: 2", app.tableFilter.compactSummary.get())
        self.assertIn("Selected: 1", app.tableFilter.compactSummary.get())
        self.assertIn("Sum: -2,00 €", app.tableFilter.compactSummary.get())
        self.assertIn("Movements: 3", app.summary.get())
        self.assertIn("Expenses: 9,00 €", app.summary.get())
        app.openDuplicates()
        self.root.update()
        self.assertIn("Shown: 1", app.duplicatesTable.tableFilter.compactSummary.get())
        self.assertIn("Expenses: 9,00 €", app.summary.get())
        app.duplicatesTable.tableFilter.text.set("not found")
        self.assertIn("Shown: 0", app.duplicatesTable.tableFilter.compactSummary.get())
        self.assertIn("Expenses: 9,00 €", app.summary.get())

        view = GenericView(self.root, lambda: self.connection, lambda: None)
        view.text.insert("1.0", "Fecha\tConcepto\tImporte\tOtro\n19 nov 2006\tA\t-2,50\t7\n20 nov 2006\tB\t \t8\n21 nov 2006\tC\tbad\t9")
        view.prepareTable()
        self.assertEqual(view.tableFilter.summary.get(), "Items: 3  |  Excluded: 2 (1 empty, 1 invalid)  |  Sum: -2,50 €")
        view.fields["amount"].current(4)
        self.root.deiconify()
        self.root.update()
        view.fields["amount"].event_generate("<<ComboboxSelected>>")
        self.assertEqual(view.tableFilter.summary.get(), "Items: 3  |  Sum: 24,00 €")
        view.tableFilter.text.set("2006-11-19")
        self.assertEqual(view.tableFilter.summary.get(), "Items: 1  |  Sum: 7,00 €")
        view.clearTable()
        self.assertEqual(view.tableFilter.summary.get(), "Items: 0  |  Sum: select an amount column")

    def testColumnVisibility(self):
        app = Application(self.root, self.connection)
        self.assertNotIn("account", app.table["displaycolumns"])
        self.assertNotIn("account", app.table["displaycolumns"])
        self.assertNotIn("account", app.duplicatesTable["displaycolumns"])
        selectColumns(app.tableFilter)
        window = next(child for child in app.table.winfo_children() if isinstance(child, tk.Toplevel))
        frame = window.winfo_children()[0]
        choices = next(child for child in frame.winfo_children() if isinstance(child, tk.ttk.Frame)).winfo_children()[0]
        choices.selection_clear(2)
        buttons = frame.winfo_children()[-1].winfo_children()
        buttons[0].invoke()
        self.assertNotIn("description", app.table["displaycolumns"])
        self.assertEqual(app.table["columns"], ("date", "type", "description", "category", "account", "amount", "accepted"))

    def testFilteredMonthlySummary(self):
        for day, kind, amount in (("2026-04-01", "Ingreso", "100"), ("2026-04-02", "Gasto", "30"),
                                  ("2026-04-03", "Ahorro", "20"), ("2026-05-01", "Ingreso", "500")):
            saveMovement(self.connection, day, kind, "Test", amount)
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        app.tableFilter.setColumnFilter("date", None, "2026-04-01", "2026-04-30")
        for text in ("Income: 600,00 €", "Expenses: 30,00 €", "Current: 550,00 €"):
            self.assertIn(text, app.summary.get())
        self.assertIn("Profit: 570,00 €", app.summary.get())
        self.assertIn("Movements: 4", app.summary.get())

    def testHeadingClickAndDoubleClick(self):
        saveMovement(self.connection, "2006-11-19", "Gasto", "One", "1")
        saveMovement(self.connection, "2006-11-20", "Gasto", "Two", "2")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        self.root.deiconify()
        self.root.update()
        table = app.table
        self.assertEqual(table.identify_region(20, 10), "heading")
        def click(time):
            table.event_generate("<ButtonPress-1>", x=20, y=10, time=time)
            table.event_generate("<ButtonRelease-1>", x=20, y=10, time=time + 10)
            self.root.update()
        with patch("filterTable.ColumnFilter") as opened:
            click(1000)
            click(1100)
            opened.assert_called_once_with(app.tableFilter, "date")
            click(2000)
            self.root.after(400, self.root.quit)
            self.root.mainloop()
            self.assertEqual(table.get_children(), ("1", "2"))
            click(3000)
            self.root.after(400, self.root.quit)
            self.root.mainloop()
            self.assertEqual(table.get_children(), ("2", "1"))
            opened.assert_called_once_with(app.tableFilter, "date")

    def testInitialColumnWidthsFit(self):
        app = Application(self.root, self.connection)
        self.root.deiconify()
        self.root.update()
        self.assertEqual(app.table.xview(), (0.0, 1.0))
        app.openDuplicates()
        self.root.update()
        self.assertEqual(app.duplicatesTable.xview(), (0.0, 1.0))

    def testMovementTypesDisplayEnglishWithoutChangingStorage(self):
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        app.movementDate.set("2006-11-19")
        app.movementType.set("Income")
        app.description.set("Test")
        app.amount.set("2")
        app.addMovement()
        self.assertEqual(getMovements(self.connection)[0][2], "Ingreso")
        self.assertEqual(app.table.set("1", "type"), "Income")

    def testCollapsibleMovementForm(self):
        app = Application(self.root, self.connection)
        self.root.geometry("720x440")
        self.root.deiconify()
        self.root.update()
        self.assertIsNone(app.movementForm)
        app.movementToggle.invoke()
        self.root.update()
        self.assertTrue(app.movementForm.winfo_ismapped())
        self.assertTrue(app.movementWindow.winfo_exists())
        button = next(child for child in app.movementForm.winfo_children() if isinstance(child, tk.ttk.Button))
        self.assertLessEqual(button.winfo_x() + button.winfo_width(), app.movementForm.winfo_width())
        app.movementDate.set("2006-11-19")
        app.description.set("Test")
        app.amount.set("2")
        app.closeMovementForm()
        self.root.update()
        self.assertIsNone(app.movementForm)
        self.assertEqual(app.description.get(), "Test")
        app.movementToggle.invoke()
        button = next(
            child for child in app.movementForm.winfo_children()
            if isinstance(child, tk.ttk.Button))
        button.invoke()
        self.assertEqual([row[3] for row in getMovements(self.connection)], ["Test"])

    def testColumnFilterControlsAndCombination(self):
        for day, description in (("19", "Compra"), ("20", "Compra"), ("21", "Otro"), ("22", "Tercero")):
            saveMovement(self.connection, f"2006-11-{day}", "Gasto", description, "1")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        app.selectAll()
        with patch("filterTable.ColumnFilter") as opened:
            self.root.tk.call(app.table.heading("description", "command"))
        opened.assert_not_called()
        self.assertEqual(app.tableFilter.sortColumn, "description")
        popup = ColumnFilter(app.tableFilter, "description")
        popup.list.selection_clear(0, "end")
        for value in ("Compra", "Otro"):
            popup.list.selection_set(popup.values.index(value))
        popup.apply()
        self.assertEqual(set(app.table.get_children()), {"1", "2", "3"})
        self.assertEqual(set(app.table.selection()), {"1", "2", "3"})
        popup = ColumnFilter(app.tableFilter, "date")
        popup.start.set("20/11/2006")
        popup.end.set("21 nov 2006")
        popup.apply()
        self.assertEqual(set(app.table.get_children()), {"2", "3"})
        self.assertEqual(set(app.table.selection()), {"2", "3"})
        popup = ColumnFilter(app.tableFilter, "date")
        popup.start.set("mal")
        with patch("filterColumn.messagebox.showerror") as error:
            popup.apply()
        error.assert_called_once()
        self.assertTrue(popup.window.winfo_exists())
        self.assertEqual(set(app.table.get_children()), {"2", "3"})
        popup.start.set("22/11/2006")
        with patch("filterColumn.messagebox.showerror") as error:
            popup.apply()
        error.assert_called_once()
        self.assertEqual(set(app.table.get_children()), {"2", "3"})
        popup.clear()
        self.assertEqual(set(app.table.get_children()), {"1", "2", "3"})
        popup = ColumnFilter(app.tableFilter, "description")
        popup.clear()
        self.assertEqual(len(app.table.get_children()), 4)
        popup = ColumnFilter(app.tableFilter, "date")
        popup.sort(False)
        self.assertEqual(app.table.get_children(), ("1", "2", "3", "4"))

    def testImportColumnFiltersAndReset(self):
        view = GenericView(self.root, lambda: self.connection, lambda: None)
        view.text.insert("1.0", "Día\tConcepto\tImporte\n19 nov 2006\tCompra\t-1\n20 nov 2006\tOtro\t-2")
        view.prepareTable()
        view.fields["date"].current(1)
        view.selectAll()
        popup = ColumnFilter(view.tableFilter, "0")
        self.assertTrue(popup.isDate)
        popup.start.set("20/11/2006")
        popup.apply()
        self.assertEqual(view.table.get_children(), ("1",))
        self.assertEqual(view.table.selection(), ("1",))
        with patch("showImport.messagebox.showinfo"):
            view.importSelected()
        self.assertEqual([row[3] for row in getMovements(self.connection)], ["Otro"])
        view = GenericView(self.root, lambda: self.connection, lambda: None)
        view.text.insert("1.0", "Fecha\tConcepto\tImporte\n19 nov 2006\tOtra\t-1")
        view.prepareTable()
        view.clearTable()
        view.text.insert("1.0", "Fecha\tConcepto\tImporte\n19 nov 2006\tNueva\t-1")
        view.prepareTable()
        self.assertEqual(view.table.get_children(), ("0",))
        self.assertEqual(view.tableFilter.columnFilters, {})

    def testDuplicateColumnFiltersAndStalePopup(self):
        for description in ("Uno", "Uno", "Dos", "Dos"):
            saveMovement(self.connection, "2006-11-19", "Gasto", description, "1")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        popup = ColumnFilter(app.duplicatesTable.tableFilter, "description")
        popup.list.selection_clear(0, "end")
        popup.list.selection_set(popup.values.index("Uno"))
        popup.apply()
        self.assertEqual(app.duplicatesTable.get_children(), ("local:2",))
        popup = ColumnFilter(app.duplicatesTable.tableFilter, "description")
        app.refresh()
        with patch("filterColumn.messagebox.showerror") as error:
            popup.clear()
        error.assert_called_once()
        popup.window.destroy()
        self.assertEqual(app.duplicatesTable.get_children(), ("local:2",))

    def testImportModalDuringInvalidRowReview(self):
        app = Application(self.root, self.connection)
        observed = []
        view = GenericView(self.root, lambda: app.connection, lambda: observed.append(self.root.grab_current()))
        self.assertIs(self.root.grab_current(), view.window)
        view.text.insert("1.0", "Fecha\tConcepto\tImporte\nmal\tCompra\t-1")
        view.prepareTable()
        view.selectAll()
        dialogs = []
        def createDialog(*args):
            dialog = InvalidRowView(*args)
            dialogs.append(dialog)
            return dialog
        def duringReview():
            dialog = dialogs[0]
            try:
                observed.append(self.root.grab_current())
                dialog.fields[0].delete(0, "end")
                dialog.fields[0].insert(0, "19 nov 2006")
                dialog.accept()
            finally:
                if dialog.window.winfo_exists(): dialog.cancel()
        view.window.after(10, duringReview)
        with patch("showInvalidRow.InvalidRowView", side_effect=createDialog), patch("showImport.messagebox.showinfo"):
            view.importSelected()
        self.assertEqual(observed, [dialogs[0].window, view.window])
        self.assertEqual(len(getMovements(self.connection)), 1)
        self.assertIsNone(self.root.grab_current())

    def testFilteringSelectionDoesNotDeleteHiddenRows(self):
        saveMovement(self.connection, "2006-11-19", "Gasto", "Visible", "1")
        saveMovement(self.connection, "2006-11-20", "Gasto", "Oculto", "1")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        app.selectAll()
        app.tableFilter.text.set("Visible")
        self.assertEqual(app.table.selection(), ("1",))
        with patch("Expenses.messagebox.askyesno", return_value=True):
            app.deleteMovement()
        self.assertEqual([row[3] for row in getMovements(self.connection)], ["Oculto"])
        app.tableFilter.text.set("")
        self.assertEqual(app.table.get_children(), ("2",))

    def testSortDoesNotInvalidateImport(self):
        view = GenericView(self.root, lambda: self.connection, lambda: None)
        view.text.insert("1.0", "Fecha\tConcepto\tImporte\n20 nov 2006\tUno\t-1\n19 nov 2006\tDos\t-2")
        view.prepareTable()
        view.selectAll()
        view.tableFilter.sort("0")
        with patch("showImport.messagebox.showinfo"):
            view.importSelected()
        self.assertEqual(len(getMovements(self.connection)), 2)

    def testLargeExistingDatabaseImport(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "existing.sqlite3"
            self.connection.close()
            self.connection = openDatabase(path)
            try:
                rows = [(index + 2, "19 nov 2006", f"Compra {index}", "-1", "") for index in range(3000)]
                importMovements(self.connection, rows)
                self.connection.close()
                self.connection = openExistingDatabase(path)
                app = Application(self.root, self.connection)
                app.setRecentPeriod(0)
                view = GenericView(self.root, lambda: self.connection, app.refresh)
                view.text.insert("1.0", "Fecha\tConcepto\tImporte\n" + "\n".join(f"19 nov 2006\tCompra {index}\t-1" for index in range(3000)))
                view.prepareTable()
                view.selectAll()
                with patch("showImport.messagebox.showinfo"):
                    view.importSelected()
                self.assertEqual(len(app.duplicatesTable.get_children()), 3000)
                self.connection.close()
                self.connection = openExistingDatabase(path)
                self.assertEqual(len(getMovements(self.connection)), 6000)
                self.assertEqual(len(getAcceptedDuplicates(self.connection)), 3000)
            finally:
                self.connection.close()
                self.connection = openDatabase(":memory:")


    def testDeleteMultipleMovements(self):
        for description in ("Uno", "Dos", "Tres"):
            saveMovement(self.connection, "2006-11-19", "Gasto", description, "1")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        app.table.selection_set("1", "3")
        with patch("Expenses.messagebox.askyesno", return_value=False):
            app.deleteMovement()
        self.assertEqual(len(getMovements(self.connection)), 3)
        with patch("Expenses.messagebox.askyesno", return_value=True) as confirm:
            app.deleteMovement()
        self.assertIn("2 movements", confirm.call_args.args[1])
        self.assertEqual([row[3] for row in getMovements(self.connection)], ["Dos"])
        app.selectAll()
        with patch("Expenses.messagebox.askyesno", return_value=True):
            app.deleteMovement()
        self.assertEqual(getMovements(self.connection), [])

    def testCreateNewDatabase(self):
        with tempfile.TemporaryDirectory() as folder:
            existing = Path(folder) / "existing.sqlite3"
            existing.write_bytes(b"existing")
            newPath = Path(folder) / "new.sqlite3"
            oldPath = Path(folder) / "old.sqlite3"
            self.connection.close()
            self.connection = openDatabase(oldPath)
            saveMovement(self.connection, "2006-11-19", "Gasto", "Compra", "1")
            app = Application(self.root, self.connection)
            with patch("Expenses.filedialog.asksaveasfilename") as choose:
                app.newFile()
            choose.assert_not_called()
            self.connection = app.connection
            try:
                self.assertEqual(getMovements(self.connection), [])
                self.assertTrue(app.isTemporary)
                self.assertIn("unsaved", app.databaseLabel.get())
                saveMovement(self.connection, "2006-11-20", "Gasto", "Nuevo", "2")
                with (patch(
                        "Expenses.filedialog.asksaveasfilename",
                        return_value=str(existing)),
                      patch("Expenses.messagebox.showinfo")):
                    self.assertTrue(app.saveFile())
                self.connection = app.connection
                reopened = openDatabase(existing)
                try:
                    self.assertEqual(
                        len(getMovements(reopened)), 1)
                finally:
                    reopened.close()
                with (patch("Expenses.rememberDatabase") as remember,
                      patch("Expenses.messagebox.showinfo"),
                      patch(
                          "Expenses.filedialog.asksaveasfilename",
                          return_value=str(newPath)) as choose):
                    self.assertTrue(app.saveFileAs())
                self.connection = app.connection
                self.assertEqual(choose.call_args.kwargs["initialfile"], "movements.sqlite3")
                remember.assert_called_once_with(str(newPath))
                self.assertFalse(app.isTemporary)
                self.assertEqual(len(getMovements(self.connection)), 1)
                self.assertTrue(newPath.samefile(self.connection.execute("PRAGMA database_list").fetchone()[2]))
                old = openDatabase(oldPath)
                try:
                    self.assertEqual(len(getMovements(old)), 1)
                finally:
                    old.close()
            finally:
                self.connection.close()
                self.connection = openDatabase(":memory:")

    def testSaveActiveDatabaseWithoutChoosingPath(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "active.sqlite3"
            self.connection.close()
            self.connection = openDatabase(path)
            app = Application(self.root, self.connection)
            self.connection.execute("INSERT INTO movements (date, type, description, cents, account) VALUES (?, ?, ?, ?, ?)",
                                    ("2006-11-19", "Gasto", "Compra", 100, ""))
            with patch("Expenses.filedialog.asksaveasfilename") as choose, patch("Expenses.messagebox.showinfo"):
                self.assertTrue(app.saveFile())
            choose.assert_not_called()
            reopened = openExistingDatabase(path)
            try:
                self.assertEqual([row[3] for row in getMovements(reopened)], ["Compra"])
            finally:
                reopened.close()
                self.connection.close()
                self.connection = openDatabase(":memory:")

    def testSaveAllDatabasesWithoutChoosingPaths(self):
        with tempfile.TemporaryDirectory() as folder:
            firstPath = Path(folder) / "first.sqlite3"
            secondPath = Path(folder) / "second.sqlite3"
            self.connection.close()
            self.connection = openDatabase(firstPath)
            second = openDatabase(secondPath)
            app = Application(self.root, self.connection, multiDatabase=True)
            with patch("Expenses.rememberDatabase"):
                app.addDatabaseTab(second, str(secondPath))
            applications = list(app.databaseApplications.values())
            applications[0].connection.execute(
                "INSERT INTO movements "
                "(date, type, description, cents, account) "
                "VALUES ('2006-11-19', 'Gasto', 'First', 100, '')")
            applications[1].connection.execute(
                "INSERT INTO movements "
                "(date, type, description, cents, account) "
                "VALUES ('2006-11-20', 'Gasto', 'Second', 200, '')")
            with (patch(
                    "Expenses.filedialog.asksaveasfilename") as choose,
                  patch("Expenses.messagebox.showinfo")):
                self.assertTrue(app.saveAllFiles())
            choose.assert_not_called()
            for path, description in (
                    (firstPath, "First"), (secondPath, "Second")):
                check = openExistingDatabase(path)
                try:
                    self.assertEqual(
                        [row[3] for row in getMovements(check)],
                        [description])
                finally:
                    check.close()
            for application in applications:
                application.connection.close()
            self.connection = openDatabase(":memory:")

    def testClearDatabase(self):
        saveMovement(self.connection, "2006-11-19", "Gasto", "Visible", "1")
        saveMovement(self.connection, "2006-11-20", "Gasto", "Oculto", "2")
        acceptDuplicates(self.connection, [1])
        app = Application(self.root, self.connection)
        app.tableFilter.text.set("Visible")
        with patch("Expenses.messagebox.askyesno", return_value=False) as confirm:
            app.clearMovements()
        self.assertIn("2 movements", confirm.call_args.args[1])
        self.assertIn("immediately", confirm.call_args.args[1])
        self.assertEqual(len(getMovements(self.connection)), 2)
        with patch("Expenses.messagebox.askyesno", return_value=True):
            app.clearMovements()
        self.assertEqual(getMovements(self.connection), [])

    def testMultipleDatabaseTabsKeepIndependentConnections(self):
        app = Application(self.root, self.connection, multiDatabase=True)
        saveMovement(app.connection, "2024-01-01", "Gasto", "Keep", "1")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "second.sqlite3"
            connection = openDatabase(path)
            connection.close()
            with (patch("Expenses.filedialog.askopenfilename", return_value=str(path)),
                  patch("Expenses.rememberDatabase")):
                app.openFile()
            self.assertEqual(len(app.databaseApplications), 2)
            second = next(value for key, value in app.databaseApplications.items()
                          if key != str(app.contentWindow))
            self.assertIsNot(second.connection, app.connection)
            self.assertEqual(
                app.databaseTabs.tab(second.contentWindow, "text"), "second.sqlite3")
            saveMovement(second.connection, "2024-01-01", "Gasto", "Second", "1")
            app.databaseTabs.select(app.contentWindow)
            self.assertEqual(
                [row[3] for row in getMovements(app.connection)], ["Keep"])
            second.connection.close()
            app.databaseApplications.pop(str(second.contentWindow))
        self.assertEqual(
            [row[3] for row in getMovements(app.connection)], ["Keep"])
        saveMovement(self.connection, "2006-11-21", "Gasto", "Nuevo", "3")
        self.assertEqual(len(getMovements(self.connection)), 2)

    def testDatabaseHeadersStayIndependent(self):
        saveMovement(self.connection, "2024-01-01", "Ingreso", "First", "10")
        app = Application(self.root, self.connection, multiDatabase=True)
        app.setRecentPeriod(0)
        second = app.addDatabaseTab(openDatabase(":memory:"))
        try:
            saveMovement(second.connection, "2025-02-01", "Gasto", "Second", "4")
            saveMovement(second.connection, "2025-03-01", "Gasto", "Third", "2")
            second.refresh()
            second.setRecentPeriod(0)
            self.root.update()
            self.assertIn("Movements: 1", app.summary.get())
            self.assertIn("Income: 10,00 €", app.summary.get())
            self.assertIn("2024-01-01", app.databaseDateRange.get())
            self.assertIn("Movements: 2", second.summary.get())
            self.assertIn("Expenses: 6,00 €", second.summary.get())
            self.assertIn("2025-02-01 to 2025-03-01", second.databaseDateRange.get())
        finally:
            second.connection.close()

    def testCategoryColorPropagatesToOtherOpenDatabasesByDefault(self):
        app = Application(self.root, self.connection, multiDatabase=True)
        secondConnection = openDatabase(":memory:")
        second = app.addDatabaseTab(secondConnection)
        category = next(
            name for name, in self.connection.execute(
                "SELECT name FROM concepts")
            if name == "ALQUILER")
        with patch(
                "manageCategoryActions.messagebox.askyesno",
                return_value=True) as confirm:
            self.assertTrue(
                app.saveCategoryColor(category, "#123456"))
        confirm.assert_called_once()
        self.assertEqual(confirm.call_args.kwargs.get("default"), "yes")
        for connection in (self.connection, secondConnection):
            self.assertEqual(
                connection.execute(
                    "SELECT color FROM concepts WHERE name = ?",
                    (category,)).fetchone(), ("#123456",))
        second.connection.close()

    def testDatabaseTabsKeepSelectedApplicationTab(self):
        app = Application(
            self.root, self.connection, multiDatabase=True)
        self.root.deiconify()
        self.root.update()
        app.tabs.select(app.categoriesFrame)
        self.root.update()
        self.assertEqual(
            app.tabs.index(app.tabs.select()),
            app.tabs.index(app.categoriesFrame))
        second = app.addDatabaseTab(openDatabase(":memory:"))
        self.root.update()
        self.assertEqual(
            second.tabs.select(), str(second.categoriesFrame))
        second.tabs.select(second.projectsFrame)
        self.root.update()
        app.databaseTabs.select(app.contentWindow)
        self.root.update()
        self.assertEqual(
            app.tabs.select(), str(app.projectsFrame))
        second.connection.close()

    def testOpenDatabaseReplacesOnlyEmptyNewTab(self):
        app = Application(self.root, self.connection, multiDatabase=True)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "opened.sqlite3"
            connection = openDatabase(path)
            saveMovement(connection, "2024-01-01", "Gasto", "Opened", "2")
            connection.close()
            with patch("Expenses.filedialog.askopenfilename",
                       return_value=str(path)), patch(
                           "Expenses.rememberDatabase"):
                app.openFile()
            self.assertEqual(len(app.databaseApplications), 1)
            opened = next(iter(app.databaseApplications.values()))
            self.assertEqual(
                app.databaseTabs.tab(opened.contentWindow, "text"),
                "opened.sqlite3")
            self.assertEqual(
                [row[3] for row in getMovements(opened.connection)], ["Opened"])
            opened.connection.close()

    def testRightClickClosesPointedDatabaseTab(self):
        app = Application(self.root, self.connection, multiDatabase=True)
        connection = openDatabase(":memory:")
        second = app.addDatabaseTab(connection)
        app.databaseTabs.select(app.contentWindow)
        with patch.object(app.databaseTabs, "index", return_value=1), patch.object(
                app.databaseTabMenu, "tk_popup") as popup, patch.object(
                app, "closeDatabaseTab") as close:
            self.assertEqual(
                app.showDatabaseTabMenu(Mock(x=10, y=5, x_root=20, y_root=30)), "break")
            self.assertEqual(str(second.contentWindow), app.databaseTabs.select())
            popup.assert_called_once_with(20, 30)
            close.assert_not_called()
            app.closeContextDatabaseTab()
            close.assert_called_once_with(str(second.contentWindow))

    def testCloseMenuFollowsOpen(self):
        app = Application(self.root, self.connection)
        menu = self.root.nametowidget(self.root["menu"])
        fileMenu = menu.nametowidget(menu.entrycget(0, "menu"))
        position = next(
            index for index in range(fileMenu.index("end") + 1)
            if fileMenu.type(index) == "command"
            and fileMenu.entrycget(index, "label") == "Open...")
        self.assertEqual(fileMenu.entrycget(position + 1, "label"), "Close")
        with patch("Expenses.closeFilesAction") as close:
            fileMenu.invoke(position + 1)
        close.assert_called_once_with(app, openDatabase)

    def testCloseFilesClosesAllDatabases(self):
        with tempfile.TemporaryDirectory() as folder:
            settings = Path(folder) / "activeDatabase.txt"
            tabs = Path(folder) / "openDatabases.json"
            with patch("manageDatabaseFiles.settingsPath", settings), patch(
                    "rememberDatabase.settingsPath", settings), patch(
                    "rememberOpenDatabases.settingsPath", settings), patch(
                    "getLastDatabase.settingsPath", settings):
                app = Application(self.root, self.connection, multiDatabase=True)
                path = Path(folder) / "saved.sqlite3"
                second = app.addDatabaseTab(openDatabase(path), path)
                app.detachDatabaseTab(str(second.contentWindow), 10, 10)
                detached = next(
                    child.detachedApplication for child in self.root.winfo_children()
                    if getattr(child, "detachedApplication", None) is not None)
                with patch.object(detached, "confirmTemporary", return_value=False):
                    detached.closeFiles()
                self.assertEqual(len(app.databaseApplications), 1)
                self.assertTrue(detached.window.winfo_exists())
                detached.closeFiles()
                self.assertFalse(detached.window.winfo_exists())
                with self.assertRaises(sqlite3.ProgrammingError):
                    second.connection.execute("SELECT 1")
                self.assertEqual(len(app.databaseApplications), 1)
                self.assertTrue(next(iter(app.databaseApplications.values())).isTemporary)
                self.assertEqual(tabs.read_text(encoding="utf-8"), "[]")
                self.assertIsNone(getLastDatabase.getLastDatabase())
                next(iter(app.databaseApplications.values())).connection.close()

    def testClearFailurePreservesMovements(self):
        saveMovement(self.connection, "2006-11-19", "Gasto", "Compra", "1")
        self.connection.execute("CREATE TRIGGER rejectDelete BEFORE DELETE ON movements BEGIN SELECT RAISE(ABORT, 'rejected'); END")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        with patch("Expenses.messagebox.askyesno", return_value=True), patch("Expenses.messagebox.showerror") as error:
            app.clearMovements()
        self.assertIn("rejected", error.call_args.args[1])
        self.assertEqual(len(getMovements(self.connection)), 1)
        self.assertEqual(len(app.table.get_children()), 1)


    def testRememberActiveDatabaseAcrossRestart(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            settings = folder / "settings.txt"
            original = folder / "original.sqlite3"
            copy = folder / "copy.sqlite3"
            fresh = folder / "fresh.sqlite3"
            originalConnection = openDatabase(original)
            saveMovement(originalConnection, "2006-11-19", "Gasto", "Guardado", "1")
            originalConnection.close()
            app = Application(self.root, self.connection)
            with (patch.object(rememberDatabase, "settingsPath", settings),
                  patch.object(getLastDatabase, "settingsPath", settings),
                  patch("Expenses.filedialog.askopenfilename", return_value=str(original))):
                app.openFile()
                self.connection = app.connection
                self.assertTrue(original.samefile(getLastDatabase.getLastDatabase()))
                with (patch("Expenses.filedialog.asksaveasfilename", return_value=str(copy)),
                      patch("Expenses.messagebox.showinfo")):
                    app.saveFileAs()
                self.connection = app.connection
                self.assertTrue(copy.samefile(getLastDatabase.getLastDatabase()))
                with patch("Expenses.tk.Tk", return_value=Mock()), patch("Expenses.Application") as created:
                    start()
                reopened = created.call_args.args[1]
                try:
                    self.assertTrue(copy.samefile(reopened.execute("PRAGMA database_list").fetchone()[2]))
                    self.assertEqual(len(getMovements(reopened)), 1)
                finally:
                    reopened.close()
                with patch("Expenses.filedialog.asksaveasfilename") as choose:
                    app.newFile()
                choose.assert_not_called()
                self.connection = app.connection
                try:
                    self.assertTrue(copy.samefile(getLastDatabase.getLastDatabase()))
                    self.assertEqual(getMovements(self.connection), [])
                    saveMovement(self.connection, "2006-11-21", "Gasto", "Nuevo", "2")
                    with (patch("Expenses.filedialog.asksaveasfilename", return_value=str(fresh)),
                          patch("Expenses.messagebox.showinfo")):
                        self.assertTrue(app.saveFile())
                    self.connection = app.connection
                    self.assertTrue(fresh.samefile(getLastDatabase.getLastDatabase()))
                    with patch("Expenses.tk.Tk", return_value=Mock()), patch("Expenses.Application") as created:
                        start()
                    reopened = created.call_args.args[1]
                    try:
                        self.assertTrue(fresh.samefile(reopened.execute("PRAGMA database_list").fetchone()[2]))
                        self.assertEqual(len(getMovements(reopened)), 1)
                    finally:
                        reopened.close()
                finally:
                    self.connection.close()
                    self.connection = openDatabase(":memory:")

    def testProtectUnsavedDatabase(self):
        app = Application(self.root, self.connection)
        app.newFile()
        self.connection = app.connection
        saveMovement(self.connection, "2006-11-19", "Gasto", "Sin guardar", "1")
        with patch("Expenses.messagebox.askyesnocancel", return_value=None):
            app.newFile()
            app.close()
        self.assertIs(app.connection, self.connection)
        self.assertTrue(self.root.winfo_exists())
        self.assertEqual(len(getMovements(self.connection)), 1)
        with (patch("Expenses.messagebox.askyesnocancel", return_value=True),
              patch("Expenses.filedialog.asksaveasfilename", return_value="")):
            app.newFile()
        self.assertIs(app.connection, self.connection)
        with patch("Expenses.messagebox.askyesnocancel", return_value=False):
            app.newFile()
        self.connection = app.connection
        self.assertEqual(getMovements(self.connection), [])

    def testEmptyNewDatabaseCanOpenAnotherWithoutSavePrompt(self):
        app = Application(self.root, self.connection)
        app.newFile()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "other.sqlite3"
            connection = openDatabase(path)
            connection.close()
            with (patch("Expenses.filedialog.askopenfilename", return_value=str(path)),
                  patch("Expenses.messagebox.askyesnocancel") as confirm,
                  patch("Expenses.rememberDatabase")):
                app.openFile()
            confirm.assert_not_called()
            self.assertFalse(app.isTemporary)
            app.connection.close()
        self.connection = openDatabase(":memory:")

    def testSaveBeforeCreatingAnotherDatabase(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "saved.sqlite3"
            app = Application(self.root, self.connection)
            app.newFile()
            self.connection = app.connection
            saveMovement(self.connection, "2006-11-19", "Gasto", "Sin guardar", "1")
            with (patch("Expenses.messagebox.askyesnocancel", return_value=True),
                  patch("Expenses.filedialog.asksaveasfilename", return_value=str(path)),
                  patch("Expenses.rememberDatabase"),
                  patch("Expenses.messagebox.showinfo")):
                app.newFile()
            self.connection = app.connection
            self.assertTrue(app.isTemporary)
            self.assertEqual(getMovements(self.connection), [])
            saved = openExistingDatabase(path)
            try:
                self.assertEqual(len(getMovements(saved)), 1)
            finally:
                saved.close()

    def testOpenProtectsUnsavedDatabase(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "existing.sqlite3"
            original = openDatabase(path)
            original.close()
            app = Application(self.root, self.connection)
            app.newFile()
            self.connection = app.connection
            saveMovement(self.connection, "2006-11-19", "Gasto", "Sin guardar", "1")
            with (patch("Expenses.filedialog.askopenfilename", return_value=str(path)),
                  patch("Expenses.messagebox.askyesnocancel", return_value=None)):
                app.openFile()
            self.assertIs(app.connection, self.connection)
            self.assertEqual(len(getMovements(self.connection)), 1)

    def testStartWithoutLastDatabaseUsesEmptySession(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            settings = folder / "settings.txt"
            with (patch.object(rememberDatabase, "settingsPath", settings),
                  patch.object(getLastDatabase, "settingsPath", settings),
                  patch("Expenses.tk.Tk", return_value=Mock()),
                  patch("Expenses.Application") as created,
                  patch("Expenses.messagebox.askyesno") as ask,
                  patch("Expenses.messagebox.showerror") as error):
                for missing in (None, folder / "missing.sqlite3"):
                    if missing: rememberDatabase.rememberDatabase(missing)
                    start()
                    opened = created.call_args.args[1]
                    try:
                        self.assertEqual(opened.execute("PRAGMA database_list").fetchone()[2], "")
                        self.assertEqual(getMovements(opened), [])
                        self.assertFalse((folder / "missing.sqlite3").exists())
                    finally:
                        opened.close()
                ask.assert_not_called()
                error.assert_not_called()

    def testStartReportsInvalidExistingDatabase(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "invalid.sqlite3"
            path.write_text("invalid", encoding="utf-8")
            with (patch("Expenses.getLastDatabase", return_value=path),
                  patch("Expenses.tk.Tk", return_value=Mock()),
                  patch("Expenses.Application") as created,
                  patch("Expenses.messagebox.showerror") as error,
                  patch("Expenses.messagebox.askyesno") as ask):
                start()
                opened = created.call_args.args[1]
                try:
                    self.assertEqual(opened.execute("PRAGMA database_list").fetchone()[2], "")
                    error.assert_called_once()
                    ask.assert_not_called()
                finally:
                    opened.close()

    def testInitialMemorySessionRequiresSaving(self):
        app = Application(self.root, self.connection)
        self.assertTrue(app.isTemporary)
        saveMovement(self.connection, "2006-11-19", "Gasto", "Sin guardar", "1")
        with patch("Expenses.messagebox.askyesnocancel", return_value=None) as confirm:
            app.newFile()
        confirm.assert_called_once()
        self.assertIs(app.connection, self.connection)

    def testDeleteMultipleDuplicates(self):
        for index in range(3):
            saveMovement(self.connection, "2006-11-19", "Gasto", "Compra", "1")
        app = Application(self.root, self.connection)
        app.setRecentPeriod(0)
        app.openDuplicates()
        app.duplicatesTable.selection_set("local:2", "local:3")
        with patch("Expenses.messagebox.askyesno", return_value=True):
            app.deleteMovement(app.duplicatesTable)
        self.assertEqual([row[0] for row in getMovements(self.connection)], [1])
        self.assertEqual(app.duplicatesTable.get_children(), ())



if __name__ == "__main__":
    unittest.main()
