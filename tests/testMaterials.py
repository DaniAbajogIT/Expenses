from tests.testSupport import prepareSourcePaths

prepareSourcePaths()

from isolateTestDesktop import isolateTestDesktop

isolateTestDesktop()

import os
import sqlite3
import tempfile
import unittest
import tkinter as tk
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from tkinter import ttk
from unittest.mock import Mock, patch

from manageProducts import saveProduct
from manageSuppliers import saveSupplier
from manageProjects import (
    deleteMaterial, materialRows, projectRows, saveMaterial, saveMovementProject,
    assignmentOptions, saveProject)
from manageTickets import ensureTicket, saveTicket, ticketRows
from parseBankAmount import parseBankAmount
from formatAmount import formatAmount
from movementItems import Item, loadTicketItems, saveTicketItems
from projectTickets.buildTicketRows import buildTicketItemRow
from projectTickets.checkTicketBudget import getTicketBudgetOverruns
from projectTickets.loadTicketScopes import loadProjectTicketScope
from projectTickets.loadProjectCharts import (
    loadProjectChartRows, loadProjectDetailChart,
    loadProjectDetailPhaseChart)
from projectTickets.saveProjectData import saveProjectOrder
from projectTickets.showTicketDialogs import showNewProductDecision, showTicketAmountDecision
from openDatabase import openDatabase
from openDatabaseDefaults import DEFAULT_CATEGORIES
from showProjectCharts import ProjectChartView, ProjectDetailChartView, groupProjectBars
from showProjectMaterials import ProjectMaterialsView
from showProducts import ProductsView
from showProjects import ProjectsView
from showSuppliers import SuppliersView
from showTickets import TicketsView
from showMovementItems import MovementItemsView
from expenseApplication.navigateApplication import NavigateApplicationMixin


class TestMaterialMigration(unittest.TestCase):
    def testMissingProjectOrderIsRejectedWithoutChanges(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "projects.sqlite3"
            connection = openDatabase(path)
            connection.execute("ALTER TABLE projects DROP COLUMN sortOrder")
            connection.executemany(
                "INSERT INTO projects (name) VALUES (?)", [("Zebra",), ("Alpha",)])
            connection.commit()
            connection.close()
            with closing(sqlite3.connect(path)) as original:
                before = list(original.iterdump())
            with self.assertRaisesRegex(ValueError, "Incompatible"):
                openDatabase(path)
            with closing(sqlite3.connect(path)) as unchanged:
                self.assertEqual(list(unchanged.iterdump()), before)

    def testProjectProgressIsWeightedFromMaterials(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof", progress=75)
        first = saveMaterial(connection, projectId, "Tiles", budget="25", progress=100)
        second = saveMaterial(connection, projectId, "Wood", budget="75", progress=40)
        self.assertEqual(connection.execute(
            "SELECT status FROM project_materials WHERE id = ?", (first,)).fetchone(), ("Closed",))
        project = projectRows(connection)[0]
        self.assertEqual((project[3], project[4]), ("Open", 55))
        materials = materialRows(connection, projectId)
        self.assertEqual([(row.status, row.progress) for row in materials], [("Closed", 100), ("Open", 40)])
        saveMaterial(connection, projectId, "Wood", identifier=second, progress=100)
        self.assertEqual((projectRows(connection)[0][3], projectRows(connection)[0][4]), ("Closed", 100))
        saveMaterial(connection, projectId, "Tiles", identifier=first, progress=99)
        self.assertEqual((projectRows(connection)[0][3], projectRows(connection)[0][4]), ("Open", 99.75))
        self.assertEqual(connection.execute(
            "SELECT status FROM project_materials WHERE id = ?", (first,)).fetchone(), ("Open",))

    def testProjectProgressAveragesMaterialsWhenBudgetsAreZero(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof", progress=75)
        self.assertEqual(projectRows(connection)[0][4], 0)
        saveMaterial(connection, projectId, "A", progress=20)
        saveMaterial(connection, projectId, "B", progress=80)
        self.assertEqual(projectRows(connection)[0][4], 50)

    def testUppercaseLinesGroupMaterialProgressByPhase(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof")
        phase = saveMaterial(
            connection, projectId, "STRUCTURE", budget="10", progress=25)
        tile = saveMaterial(
            connection, projectId, "Tile", budget="20", progress=90)
        finishing = saveMaterial(
            connection, projectId, "FINISHING", budget="30", progress=60)
        paint = saveMaterial(
            connection, projectId, "Paint", budget="40", progress=10)
        self.assertEqual(
            [row.progress for row in materialRows(connection, projectId)],
            [25, 25, 60, 60])
        saveMaterial(
            connection, projectId, "STRUCTURE",
            identifier=phase, progress=40)
        self.assertEqual(
            connection.execute(
                "SELECT progress FROM project_materials "
                "WHERE id = ?", (tile,)).fetchone(), (40,))
        phases, phaseLabels = loadProjectDetailPhaseChart(
            connection, projectId)
        self.assertEqual(
            phases,
            [("STRUCTURE", 2000, 0, 40, phase),
             ("FINISHING", 4000, 0, 60, finishing)])
        self.assertEqual(
            phaseLabels, {tile: "STRUCTURE", paint: "FINISHING"})
        self.assertEqual(
            connection.execute(
                "SELECT budgetCents FROM project_materials "
                "WHERE id IN (?, ?) ORDER BY sortOrder", (phase, finishing)
            ).fetchall(),
            [(2000,), (4000,)])
        self.assertEqual(projectRows(connection)[0][2], 6000)
        self.assertIsNone(connection.execute(
            "SELECT 1 FROM project_materials "
            "WHERE id = ? AND budgetCents != 2000",
            (phase,)).fetchone())

    def testTicketBudgetProjectionHandlesSplitAndAutomaticBudgets(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof")
        first = saveMaterial(connection, projectId, "Tiles", budget="1")
        second = saveMaterial(connection, projectId, "Other", budget="10")
        ticketId = ensureTicket(connection, None)
        item = Item("Tile", unitPriceCents=201, projectId=projectId, ticketId=ticketId)
        self.assertEqual(getTicketBudgetOverruns(connection, [ticketId], [item]), [
            ("Material Roof / Tiles", 101, 100)])
        item.unitPriceCents = 200
        self.assertEqual(getTicketBudgetOverruns(connection, [ticketId], [item]), [])
        item.materialId = first
        item.unitPriceCents = 1101
        self.assertEqual(getTicketBudgetOverruns(connection, [ticketId], [item]), [
            ("Project Roof", 1101, 1100), ("Material Roof / Tiles", 1101, 100)])
        connection.execute("UPDATE project_materials SET automaticBudget = 1 WHERE id = ?", (first,))
        self.assertEqual(getTicketBudgetOverruns(connection, [ticketId], [item]), [])
        self.assertEqual(connection.execute(
            "SELECT budgetCents FROM project_materials WHERE id = ?", (second,)).fetchone(), (1000,))

    def testTicketBudgetProjectionAccountsForReplacedMovement(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof")
        saveMaterial(connection, projectId, "Tiles", budget="10")
        movementId = connection.execute(
            "INSERT INTO movements (date, type, description, cents) "
            "VALUES ('2026-01-01', 'Gasto', 'Tile', 900)").lastrowid
        saveMovementProject(connection, movementId, projectId)
        ticketId = ensureTicket(connection, movementId)
        item = Item("Tile", unitPriceCents=900, projectId=projectId, ticketId=ticketId)
        self.assertEqual(getTicketBudgetOverruns(connection, [ticketId], [item]), [])

    def testTicketBudgetProjectionIgnoresUnchangedOrReducedOverruns(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof")
        materialId = saveMaterial(connection, projectId, "Tiles", budget="10")
        ticketId = ensureTicket(connection, None)
        saveTicketItems(connection, ticketId, [
            Item("Tile", unitPriceCents=1200, projectId=projectId, materialId=materialId)])
        item = loadTicketItems(connection, ticketId)[0]
        self.assertEqual(getTicketBudgetOverruns(connection, [ticketId], [item]), [])
        item.unitPriceCents = 1100
        self.assertEqual(getTicketBudgetOverruns(connection, [ticketId], [item]), [])
        item.unitPriceCents = 1300
        self.assertEqual(getTicketBudgetOverruns(connection, [ticketId], [item]), [
            ("Project Roof", 1300, 1000), ("Material Roof / Tiles", 1300, 1000)])

    def testTicketBudgetProjectionUsesAutomaticallyMatchedMaterial(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof")
        productId = saveProduct(connection, "Tile", "units", "2")
        saveMaterial(connection, projectId, "Tiles", productId=productId, budget="1")
        saveMaterial(connection, projectId, "Other", budget="10")
        ticketId = ensureTicket(connection, None)
        item = Item("Tile", unitPriceCents=200, projectId=projectId, ticketId=ticketId)
        self.assertEqual(getTicketBudgetOverruns(connection, [ticketId], [item], True), [
            ("Material Roof / Tiles", 200, 100)])

    def testMissingAutomaticBudgetIsRejectedWithoutChanges(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "projects.sqlite3"
            connection = openDatabase(path)
            projectId = saveProject(connection, "Roof")
            saveMaterial(connection, projectId, "Tiles", budget="20")
            ticketId = ensureTicket(connection, None)
            saveTicketItems(connection, ticketId, [
                Item("Loose", unitPriceCents=101, projectId=projectId)])
            connection.execute(
                "UPDATE projects SET variosBudgetCents = 700 WHERE id = ?",
                (projectId,))
            for name in (
                    "allocate_project_item_insert", "allocate_project_item_update",
                    "allocate_project_item_delete", "allocate_project_material_insert",
                    "allocate_project_material_delete"):
                connection.execute(f"DROP TRIGGER {name}")
            connection.execute("DROP VIEW project_item_allocations")
            connection.execute(
                "ALTER TABLE project_materials DROP COLUMN automaticBudget")
            connection.commit()
            connection.close()
            with closing(sqlite3.connect(path)) as original:
                before = list(original.iterdump())
            for _ in range(2):
                with self.assertRaisesRegex(ValueError, "Incompatible"):
                    openDatabase(path)
                with closing(sqlite3.connect(path)) as unchanged:
                    self.assertEqual(list(unchanged.iterdump()), before)

    def testProjectBudgetRecalculatesOnReopenWithoutDiscardingManualValue(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "projects.sqlite3"
            connection = openDatabase(path)
            identifier = saveProject(connection, "Roof")
            saveMaterial(connection, identifier, "Tiles", budget="20")
            with connection:
                connection.execute(
                    "UPDATE projects SET manualBudgetCents = 10000, estimatedCents = 10000 WHERE id = ?",
                    (identifier,))
            connection.close()
            connection = openDatabase(path)
            try:
                self.assertEqual(connection.execute(
                    "SELECT estimatedCents, manualBudgetCents FROM projects WHERE id = ?",
                    (identifier,)).fetchone(), (2000, 10000))
                saveMaterial(connection, identifier, "Glue", budget="10")
                self.assertEqual(connection.execute(
                    "SELECT estimatedCents FROM projects WHERE id = ?",
                    (identifier,)).fetchone(), (3000,))
            finally:
                connection.close()
            connection = openDatabase(path)
            try:
                self.assertEqual(connection.execute(
                    "SELECT estimatedCents FROM projects WHERE id = ?",
                    (identifier,)).fetchone(), (3000,))
            finally:
                connection.close()

    def testLegacyRelationsAreRejectedWithoutChanges(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "legacy.sqlite3"
            connection = sqlite3.connect(path)
            connection.executescript("""
                CREATE TABLE movements (
                    id INTEGER PRIMARY KEY, date TEXT NOT NULL,
                    type TEXT NOT NULL, description TEXT NOT NULL,
                    cents INTEGER NOT NULL, account TEXT DEFAULT '',
                    duplicateAccepted INTEGER DEFAULT 0);
                INSERT INTO movements
                    VALUES (1, '2026-01-01', 'Gasto', 'Tiles', -2500, '', 0);
                CREATE TABLE projects (
                    id INTEGER PRIMARY KEY, name TEXT NOT NULL,
                    estimatedCents INTEGER DEFAULT 0,
                    status TEXT DEFAULT 'Planned', progress INTEGER DEFAULT 0,
                    budgetCreated INTEGER DEFAULT 0, days INTEGER DEFAULT 1);
                INSERT INTO projects (id, name) VALUES (1, 'Roof');
                CREATE TABLE project_budgets (
                    id INTEGER PRIMARY KEY, projectId INTEGER NOT NULL,
                    parentId INTEGER, stage TEXT NOT NULL,
                    startDate TEXT NOT NULL, days INTEGER NOT NULL,
                    budgetCents INTEGER NOT NULL, status TEXT NOT NULL);
                INSERT INTO project_budgets VALUES
                    (4, 1, NULL, 'Tiles', '2026-01-03', 7, 5000, 'Planned');
                CREATE TABLE project_budget_movements (
                    projectBudgetId INTEGER NOT NULL,
                    movementId INTEGER PRIMARY KEY);
                INSERT INTO project_budget_movements VALUES (4, 1);
                CREATE TABLE tickets (
                    id INTEGER PRIMARY KEY, movementId INTEGER UNIQUE,
                    name TEXT NOT NULL, supplier TEXT NOT NULL DEFAULT '',
                    notes TEXT NOT NULL DEFAULT '');
                INSERT INTO tickets (id, movementId, name) VALUES
                    (2, 1, 'Tiles');
                CREATE TABLE movement_items (
                    id INTEGER PRIMARY KEY, ticketId INTEGER NOT NULL,
                    concept TEXT NOT NULL, magnitude TEXT NOT NULL DEFAULT '',
                    unitPriceCents INTEGER NOT NULL, units TEXT NOT NULL,
                    totalCents INTEGER NOT NULL, projectId INTEGER,
                    projectBudgetId INTEGER, supplier TEXT NOT NULL DEFAULT '',
                    productId INTEGER);
                INSERT INTO movement_items VALUES
                    (3, 2, 'Tile', 'm2', 2500, '1', 2500, NULL, 4, '', NULL);
            """)
            connection.commit()
            connection.close()
            with closing(sqlite3.connect(path)) as original:
                before = list(original.iterdump())
            with self.assertRaisesRegex(ValueError, "Incompatible"):
                openDatabase(path)
            with closing(sqlite3.connect(path)) as unchanged:
                self.assertEqual(list(unchanged.iterdump()), before)

    def testLinkedProductBudgetFollowsQuantity(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof", "50,00")
        productId = saveProduct(
            connection, "Ceramic tile", "m2", "12,34", "Builder")
        materialId = saveMaterial(
            connection, projectId, "Tiles",
            productId=productId, totalUnits="30", unit="m2",
            budget="8,00")
        material = materialRows(connection, projectId)[0]
        self.assertEqual(material.identifier, materialId)
        self.assertEqual(material.budgetCents, 37020)
        self.assertEqual(material.unitPriceCents, 1234)
        self.assertEqual(material.magnitude, "m2")
        self.assertEqual(material.supplier, "Builder")
        self.assertEqual(material.totalUnits, "30")
        self.assertEqual(
            connection.execute(
                "SELECT estimatedCents FROM projects WHERE id = ?",
                (projectId,)).fetchone(), (37020,))
        manualId = saveMaterial(
            connection, projectId, "Labor", budget="8,00")
        manual = next(
            row for row in materialRows(connection, projectId)
            if row.identifier == manualId)
        self.assertEqual(manual.budgetCents, 800)
        self.assertEqual(
            connection.execute(
                "SELECT estimatedCents FROM projects WHERE id = ?",
                (projectId,)).fetchone(), (37820,))

    def testLinkedProductQuantityUpdatesAutomaticProjectBudget(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof")
        productId = saveProduct(
            connection, "Tile", "m2", "10,00")
        materialId = saveMaterial(
            connection, projectId, "Tiles",
            productId=productId, totalUnits="2")
        self.assertEqual(
            materialRows(connection, projectId)[0].budgetCents, 2000)
        saveMaterial(
            connection, projectId, "Tiles",
            identifier=materialId, totalUnits="3",
            automaticBudget=True)
        self.assertEqual(
            connection.execute(
                "SELECT estimatedCents FROM projects WHERE id = ?",
                (projectId,)).fetchone(), (3000,))
        saveProduct(
            connection, "Tile", "m2", "12,00",
            identifier=productId)
        self.assertEqual(
            connection.execute(
                "SELECT estimatedCents FROM projects WHERE id = ?",
                (projectId,)).fetchone(), (3600,))

    def testUnlinkedMaterialQuantityKeepsManualBudget(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof")
        materialId = saveMaterial(
            connection, projectId, "Labor",
            totalUnits="2", budget="50,00")
        saveMaterial(
            connection, projectId, "Labor",
            identifier=materialId, totalUnits="3", budget="50,00")
        self.assertEqual(
            materialRows(connection, projectId)[0].budgetCents, 5000)

    def testSplitAllocatesExactlyAcrossMaterials(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof")
        first = saveMaterial(connection, projectId, "Tiles", budget="20")
        second = saveMaterial(connection, projectId, "Glue", budget="10")
        ticketId = ensureTicket(connection, None)
        split = Item("Loose", "units", 101, "1", projectId=projectId)
        direct = Item("Tile", "units", 70, "1",
                      projectId=projectId, materialId=second)
        saveTicketItems(connection, ticketId, [split, direct])
        rows = {row.identifier: row for row in materialRows(connection, projectId)}
        self.assertEqual((rows[first].spentCents, rows[second].spentCents),
                         (51, 120))
        self.assertEqual((rows[first].itemCount, rows[second].itemCount), (1, 2))
        self.assertEqual(sum(row.spentCents for row in rows.values()), 171)
        project = next(row for row in projectRows(connection) if row[0] == projectId)
        self.assertEqual((project[5], project[6]), (171, 2))
        self.assertEqual([row.name for row in rows.values()], ["Tiles", "Glue"])
        tickets = {ticket.identifier: ticket for ticket in ticketRows(connection)}
        firstScope = loadProjectTicketScope(connection, tickets, projectId, first)
        secondScope = loadProjectTicketScope(connection, tickets, projectId, second)
        self.assertEqual([item.concept for item in firstScope.items], ["Loose"])
        self.assertEqual([item.concept for item in secondScope.items], ["Loose", "Tile"])
        third = saveMaterial(connection, projectId, "Wood")
        rows = {row.identifier: row for row in materialRows(connection, projectId)}
        self.assertEqual([rows[item].spentCents for item in (first, second, third)],
                         [34, 104, 33])
        self.assertEqual(sum(row.spentCents for row in rows.values()), 171)
        split.unitPriceCents = 2
        saveTicketItems(connection, ticketId, [split, direct])
        rows = {row.identifier: row for row in materialRows(connection, projectId)}
        self.assertEqual([rows[item].spentCents for item in (first, second, third)],
                         [1, 71, 0])

    def testPhaseItemsIncludeDirectAndChildMaterialLines(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof")
        phase = saveMaterial(connection, projectId, "STRUCTURE")
        first = saveMaterial(connection, projectId, "Tiles")
        second = saveMaterial(connection, projectId, "Glue")
        nextPhase = saveMaterial(connection, projectId, "FINISHING")
        paint = saveMaterial(connection, projectId, "Paint")
        ticketId = ensureTicket(connection, None)
        saveTicketItems(connection, ticketId, [
            Item("Phase item", projectId=projectId, materialId=phase,
                 ticketId=ticketId),
            Item("Tile item", projectId=projectId, materialId=first,
                 ticketId=ticketId),
            Item("Glue item", projectId=projectId, materialId=second,
                 ticketId=ticketId),
            Item("Paint item", projectId=projectId, materialId=paint,
                 ticketId=ticketId)])
        tickets = {
            ticket.identifier: ticket
            for ticket in ticketRows(connection)}
        phaseScope = loadProjectTicketScope(
            connection, tickets, projectId, phase)
        self.assertCountEqual(
            [item.concept for item in phaseScope.items],
            ["Phase item", "Tile item", "Glue item"])
        self.assertEqual(
            materialRows(connection, projectId)[0].itemCount,
            len(phaseScope.items))
        nextScope = loadProjectTicketScope(
            connection, tickets, projectId, nextPhase)
        self.assertEqual(
            [item.concept for item in nextScope.items], ["Paint item"])

    def testAutomaticVariousTracksSpendingAndManualBudget(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof")
        ticketId = ensureTicket(connection, None)
        first = Item("First", unitPriceCents=101, projectId=projectId)
        second = Item("Second", unitPriceCents=250, projectId=projectId)
        saveTicketItems(connection, ticketId, [first, second])
        various = materialRows(connection, projectId)[0]
        self.assertIsInstance(various.identifier, int)
        self.assertEqual((various.name, various.spentCents, various.budgetCents),
                         ("Varios", 351, 351))
        self.assertEqual((various.totalUnits, various.magnitude), ("1", "units"))
        first.unitPriceCents = 200
        saveTicketItems(connection, ticketId, [first])
        various = materialRows(connection, projectId)[0]
        self.assertEqual((various.spentCents, various.budgetCents), (200, 200))
        saveMaterial(connection, projectId, "Varios",
                     identifier=various.identifier, budget="10")
        first.unitPriceCents = 300
        saveTicketItems(connection, ticketId, [first])
        various = materialRows(connection, projectId)[0]
        self.assertEqual((various.spentCents, various.budgetCents), (300, 1000))

    def testDeletingLastMaterialCreatesAutomaticVarious(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof")
        materialId = saveMaterial(connection, projectId, "Tiles", budget="20")
        ticketId = ensureTicket(connection, None)
        item = Item("Tile", unitPriceCents=300, projectId=projectId,
                    materialId=materialId)
        saveTicketItems(connection, ticketId, [item])
        deleteMaterial(connection, materialId)
        various = materialRows(connection, projectId)[0]
        self.assertEqual((various.name, various.spentCents, various.budgetCents),
                         ("Varios", 300, 300))
        self.assertEqual((various.totalUnits, various.magnitude), ("1", "units"))
        self.assertIsNone(loadTicketItems(connection, ticketId)[0].materialId)

    def testAutomaticVariousDefaultsPersistWithoutOverwritingEdits(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "projects.sqlite3"
            connection = openDatabase(path)
            projectId = saveProject(connection, "Roof")
            ticketId = ensureTicket(connection, None)
            saveTicketItems(connection, ticketId, [Item("First", projectId=projectId)])
            various = materialRows(connection, projectId)[0]
            saveMaterial(connection, projectId, various.name, identifier=various.identifier,
                         totalUnits="", unit="")
            connection.close()
            connection = openDatabase(path)
            try:
                various = materialRows(connection, projectId)[0]
                self.assertEqual((various.totalUnits, various.magnitude), ("", ""))
                secondProject = saveProject(connection, "Garden")
                saveTicketItems(connection, ticketId, [Item("Second", projectId=secondProject)])
                various = materialRows(connection, secondProject)[0]
                self.assertEqual((various.totalUnits, various.magnitude), ("1", "units"))
            finally:
                connection.close()

    def testRejectedTicketDoesNotCreateFallbackMaterial(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof")
        movementId = connection.execute(
            "INSERT INTO movements (date, type, description, cents) "
            "VALUES ('2026-01-01', 'Gasto', 'Small', -100)").lastrowid
        ticketId = ensureTicket(connection, movementId)
        with self.assertRaises(ValueError):
            saveTicketItems(connection, ticketId, [
                Item("Too much", unitPriceCents=101, projectId=projectId)])
        self.assertEqual(materialRows(connection, projectId), [])
        self.assertEqual(loadTicketItems(connection, ticketId), [])

    def testAmbiguousProductSplitsAmongMaterials(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof")
        productId = saveProduct(connection, "Tile", "m2", "10,00")
        saveMaterial(
            connection, projectId, "Front", productId=productId,
            totalUnits="1")
        saveMaterial(
            connection, projectId, "Back", productId=productId,
            totalUnits="1")
        ticketId = ensureTicket(connection, None)
        saveTicketItems(connection, ticketId, [
            Item("Tile", "m2", 1000, "1",
                 projectId=projectId, productId=productId,
                 ticketId=ticketId)])
        self.assertIsNone(
            loadTicketItems(connection, ticketId)[0].materialId)
        rows = materialRows(connection, projectId)
        self.assertEqual([row.name for row in rows], ["Front", "Back"])
        self.assertEqual([row.spentCents for row in rows], [500, 500])

    def testMovementAssignmentAutoLinksUniqueProduct(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof")
        productId = saveProduct(connection, "Tile", "m2", "10,00")
        materialId = saveMaterial(
            connection, projectId, "Tiles",
            productId=productId, totalUnits="2")
        movementId = connection.execute(
            "INSERT INTO movements "
            "(date, type, description, cents) VALUES "
            "('2026-01-01', 'Gasto', 'Tile', -1000)").lastrowid
        ticketId = ensureTicket(connection, movementId)
        saveTicketItems(connection, ticketId, [
            Item("Tile", "m2", 1000, "1",
                 productId=productId, ticketId=ticketId)])
        saveMovementProject(connection, movementId, projectId)
        self.assertEqual(
            loadTicketItems(connection, ticketId)[0].materialId,
            materialId)
        deleteMaterial(connection, materialId)
        item = loadTicketItems(connection, ticketId)[0]
        self.assertEqual(item.projectId, projectId)
        self.assertIsNone(item.materialId)
        self.assertIn(
            "Varios", [row.name for row in materialRows(
                connection, projectId)])

    def testProductEditDoesNotChangeMaterialBudget(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof", "100,00")
        productId = saveProduct(
            connection, "Tile", "m2", "10,00")
        materialId = saveMaterial(
            connection, projectId, "Tiles",
            productId=productId, totalUnits="30", unit="m2",
            budget="25,00")
        saveProduct(
            connection, "Tile", "m2", "12,00",
            identifier=productId)
        material = next(
            row for row in materialRows(connection, projectId)
            if row.identifier == materialId)
        self.assertEqual(material.budgetCents, 2500)

    def testTicketItemSavePreservesIdentifiers(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        ticketId = ensureTicket(connection, None)
        items = [Item("One", "units", 100, "1", ticketId=ticketId)]
        saveTicketItems(connection, ticketId, items)
        identifier = items[0].identifier
        items[0].units = "2"
        saveTicketItems(connection, ticketId, items)
        self.assertEqual(items[0].identifier, identifier)
        self.assertEqual(
            loadTicketItems(connection, ticketId)[0].units, "2")
        self.assertEqual(
            len(loadTicketItems(connection, ticketId)), 1)

    def testProjectAssignmentOptionsUseDirectIdentifiers(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof")
        self.assertEqual(
            assignmentOptions(connection)["Roof"], projectId)

    def testMaterialProgressOverridesLegacyProjectProgress(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(
            connection, "Roof", progress=65)
        materialId = saveMaterial(
            connection, projectId, "Legacy progress",
            budget="10,00", progress=10)
        self.assertEqual(
            connection.execute(
                "SELECT progress FROM projects WHERE id = ?",
                (projectId,)).fetchone(), (65,))
        from manageProjects import projectRows
        self.assertEqual(projectRows(connection)[0][4], 10)
        item = Item(
            "Tile", projectId=projectId,
            materialId=materialId)
        self.assertEqual(
            buildTicketItemRow(
                item, "Ticket", "Roof", "Legacy progress")[-1],
            "Legacy progress")

    def testProjectOverviewShowsProgressWithoutBudgets(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        first = saveProject(connection, "Galliner", progress=30)
        firstMaterial = saveMaterial(connection, first, "A", progress=30)
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        chart = ProjectChartView(root, connection, lambda: None)
        chart.stacked.set(False)
        self.assertEqual(chart.overviewMetrics, (0, 0, 0, 30))
        with patch.object(chart.canvas, "winfo_width", return_value=800), patch.object(
                chart.canvas, "winfo_height", return_value=300):
            chart.draw()
        backgrounds = chart.canvas.find_withtag("overviewBar")
        background = chart.canvas.coords(backgrounds[2])
        fills = [item for item in chart.canvas.find_all()
                 if chart.canvas.type(item) == "rectangle"
                 and chart.canvas.itemcget(item, "fill") == chart.COLORS["Progress"]
                 and abs(chart.canvas.coords(item)[1] - background[1]) < 0.1]
        self.assertEqual(len(fills), 1)
        fill = chart.canvas.coords(fills[0])
        self.assertAlmostEqual((fill[2] - fill[0]) / (background[2] - background[0]), 0.3)
        second = saveProject(connection, "Invernadero", progress=0)
        saveMaterial(connection, second, "B", progress=0)
        chart.refresh()
        self.assertEqual(chart.overviewMetrics[3], 15)
        saveMaterial(connection, first, "A", identifier=firstMaterial, progress=100)
        chart.refresh()
        self.assertEqual(chart.overviewMetrics[3], 0)
        chart.showFinished.set(True)
        chart.refresh()
        self.assertEqual(chart.overviewMetrics[3], 50)

    def testProjectOverviewKeepsBudgetWeightedProgress(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        first = saveProject(connection, "First", progress=30)
        second = saveProject(connection, "Second", progress=70)
        saveMaterial(connection, first, "A", budget="10", progress=30)
        saveMaterial(connection, second, "B", budget="30", progress=70)
        from projectTickets.loadProjectCharts import loadProjectChartOverview
        self.assertEqual(loadProjectChartOverview(connection)[3], 60)

    def testProjectProgressBarDisplaysPercentage(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof", progress=30)
        saveMaterial(connection, projectId, "Tiles", budget="20", progress=30)
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        chart = ProjectChartView(root, connection, lambda: None)
        chart.stacked.set(False)
        with patch.object(chart.canvas, "winfo_width", return_value=800), patch.object(
                chart.canvas, "winfo_height", return_value=300):
            chart.draw()
        labels = [chart.canvas.itemcget(item, "text")
                  for item in chart.canvas.find_withtag(f"project{projectId}")
                  if chart.canvas.type(item) == "text"]
        self.assertIn("20", labels)
        self.assertIn("0", labels)
        self.assertIn("30%", labels)
        self.assertNotIn("6", labels)
        with patch.object(chart.canvas, "winfo_width", return_value=800), patch.object(
                chart.canvas, "winfo_height", return_value=300):
            chart.stacked.set(True)
        self.assertTrue(chart.canvas.find_withtag("stackedProgress"))
        labels = [chart.canvas.itemcget(item, "text")
                  for item in chart.canvas.find_withtag(f"project{projectId}")
                  if chart.canvas.type(item) == "text"]
        self.assertTrue(any("30%" in label for label in labels))

    def testProjectBudgetPiesGroupSmallSharesBesideOverview(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        for kind in ("projects", "materials"):
            with self.subTest(kind=kind):
                connection = openDatabase(":memory:")
                self.addCleanup(connection.close)
                projectId = saveProject(connection, "Roof")
                for name, budget in (
                        ("Large", "95"), ("Boundary", "3"),
                        ("Tiny", "1"), ("Smaller", "1"), ("Zero", "0")):
                    targetId = (
                        saveProject(connection, name)
                        if kind == "projects" else projectId)
                    saveMaterial(connection, targetId, name, budget=budget)
                if kind == "projects":
                    finishedId = saveProject(connection, "Finished", progress=100)
                    saveMaterial(connection, finishedId, "Finished material", budget="1000", progress=100)
                    chart = ProjectChartView(root, connection, lambda: None)
                else:
                    chart = ProjectDetailChartView(root, connection, projectId)
                with patch.object(chart.canvas, "winfo_width", return_value=800), patch.object(
                        chart.canvas, "winfo_height", return_value=200):
                    for stacked in (False, True):
                        chart.stacked.set(stacked)
                        chart.draw()
                        labels = [
                            chart.canvas.itemcget(item, "text")
                            for item in chart.canvas.find_withtag("budgetPieLegend")]
                        self.assertCountEqual(
                            labels, ["Large: 95.0%", "Boundary: 3.0%", "Varios: 2.0%"])
                        slices = chart.canvas.find_withtag("budgetPieSlice")
                        self.assertEqual(len(slices), 3)
                        for item, label in zip(slices, labels):
                            percentage = float(label.rsplit(": ", 1)[1].rstrip("%"))
                            self.assertAlmostEqual(
                                abs(float(chart.canvas.itemcget(item, "extent"))), percentage * 3.6)
                        overview = chart.canvas.bbox("overviewBar")
                        pie = chart.canvas.bbox("budgetPie")
                        self.assertGreater(pie[1], overview[3])
                        region = tuple(map(float, chart.canvas.cget("scrollregion").split()))
                        self.assertGreaterEqual(region[3], pie[3])
                        comparison = chart.canvas.bbox(
                            "material" if kind == "materials" else "projectGrouped")
                        self.assertLess(pie[2], comparison[0])
                    if kind == "projects":
                        chart.showFinished.set(True)
                        chart.refresh()
                        labels = [
                            chart.canvas.itemcget(item, "text")
                            for item in chart.canvas.find_withtag("budgetPieLegend")]
                        self.assertIn("Finished: 90.9%", labels)

    def testProjectsChartStacksOverviewAndPieBesideBottomAlignedBars(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        identifiers = []
        for index in range(5):
            projectId = saveProject(connection, f"Project {index}")
            saveMaterial(connection, projectId, "Material", budget="20", progress=25)
            identifiers.append(projectId)
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        chart = ProjectChartView(root, connection, lambda: None)
        with patch.object(chart.canvas, "winfo_width", return_value=1200), patch.object(
                chart.canvas, "winfo_height", return_value=300):
            for stacked in (True, False):
                chart.stacked.set(stacked)
                chart.draw()
                overview = chart.canvas.bbox("overviewBar")
                pie = chart.canvas.bbox("budgetPie")
                comparison = chart.canvas.bbox(f"project{identifiers[0]}")
                self.assertGreater(pie[1], overview[3])
                self.assertLess(pie[2], comparison[0])
                bars = chart.canvas.find_withtag("overviewBar")
                self.assertEqual(chart.canvas.coords(bars[1])[1] - chart.canvas.coords(bars[0])[1], 22)
                self.assertEqual(chart.canvas.coords(bars[2])[1] - chart.canvas.coords(bars[1])[1], 22)
                status = next(item for item in chart.canvas.find_withtag(f"project{identifiers[0]}")
                              if chart.canvas.type(item) == "text"
                              and chart.canvas.itemcget(item, "text").startswith("Open"))
                self.assertLessEqual(chart.canvas.bbox(status)[3], 300)
                self.assertEqual(float(chart.canvas.cget("scrollregion").split()[2]), 1200)
                sliceId = chart.canvas.find_withtag("budgetPieSlice")[0]
                bounds = chart.canvas.coords(sliceId)
                self.assertGreater(bounds[2] - bounds[0], 130)

    def testProjectChartsCompactAxisKeepsBarsAndLabelsAccessible(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof")
        for index in range(20):
            name = f"Long project or material name number {index}"
            saveMaterial(connection, projectId, name, budget="12.75")
            other = saveProject(connection, name)
            saveMaterial(connection, other, "Material", budget="12.75")
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        for chart in (ProjectChartView(root, connection, lambda: None),
                      ProjectDetailChartView(root, connection, projectId)):
            chart.groupSmall.set(False)
            self.assertFalse(hasattr(chart, "legend"))
            with patch.object(chart.canvas, "winfo_width", return_value=800), patch.object(
                    chart.canvas, "winfo_height", return_value=300):
                for stacked in (True, False):
                    chart.stacked.set(stacked)
                    chart.compactX.set(False)
                    chart.draw()
                    normalWidth = float(chart.canvas.cget("scrollregion").split()[2])
                    chart.compactX.set(True)
                    chart.draw()
                    compactWidth = float(chart.canvas.cget("scrollregion").split()[2])
                    self.assertLessEqual(compactWidth, normalWidth)
                    self.assertFalse(chart.canvas.cget("yscrollcommand"))
                    self.assertEqual(float(chart.canvas.cget("scrollregion").split()[3]), 300)
                    self.assertGreater(chart.canvas.bbox("budgetPie")[1],
                                       chart.canvas.bbox("overviewBar")[3])
                    names = chart.canvas.find_withtag("compactName")
                    self.assertEqual(len(names), 21 if isinstance(chart, ProjectChartView) else 20)
                    bounds = [chart.canvas.bbox(item) for item in names]
                    self.assertTrue(all(0 <= box[1] < box[3] <= 300 for box in bounds))
                    self.assertTrue(all(first[2] < second[0] for first, second in zip(bounds, bounds[1:])))
                    truncated = next(item for item in names if "…" in chart.canvas.itemcget(item, "text"))
                    self.assertTrue(chart.canvas.tag_bind(truncated, "<Enter>"))
                    if stacked:
                        amounts = chart.canvas.find_withtag("chartAmounts")
                        self.assertTrue(amounts)
                        self.assertTrue(all("," not in chart.canvas.itemcget(item, "text")
                                            and "%" not in chart.canvas.itemcget(item, "text")
                                            for item in amounts))
                        self.assertTrue(any("13 €" in chart.canvas.itemcget(item, "text")
                                            for item in amounts))
                        self.assertTrue(all(0 <= chart.canvas.bbox(item)[1]
                                            and chart.canvas.bbox(item)[3] <= 300 for item in amounts))

    def testMaterialChartAutoCompactsBeforeGroupingSmallRows(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof")
        for index in range(10):
            saveMaterial(
                connection, projectId,
                f"Material with long name {index}", budget="1")
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        chart = ProjectDetailChartView(
            root, connection, projectId)
        with patch.object(
                chart.canvas, "winfo_width", return_value=900), patch.object(
                chart.canvas, "winfo_height", return_value=300):
            chart.draw()
        self.assertTrue(chart.compactX.get())
        self.assertEqual(chart.groupedMaterialIds, ())
        self.assertFalse(chart.canvas.find_withtag("materialGrouped"))
        self.assertEqual(
            len({
                tag for item in chart.canvas.find_withtag("material")
                for tag in chart.canvas.gettags(item)
                if tag.startswith("materialItem")}),
            10)

    def testCompactMaterialNameShowsFullTextOnHover(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof")
        name = "Long material name number 0 with much extra text"
        saveMaterial(connection, projectId, name, budget="12.75")
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.geometry("900x340+0+0")
        chart = ProjectDetailChartView(root, connection, projectId)
        chart.pack(fill="both", expand=True)
        chart.compactX.set(True)
        root.update()
        item = chart.canvas.find_withtag("compactName")[0]
        self.assertTrue(chart.canvas.itemcget(item, "text").endswith("…"))
        left, top, right, bottom = chart.canvas.bbox(item)
        chart.canvas.event_generate("<Motion>", x=(left + right) // 2, y=(top + bottom) // 2)
        root.update()
        self.assertEqual(chart.labelTooltipLabel.cget("text"), name)
        self.assertEqual(chart.labelTooltip.state(), "normal")
        chart.canvas.event_generate("<Motion>", x=4, y=4)
        root.update()
        self.assertEqual(chart.labelTooltip.state(), "withdrawn")

    def testProjectBarClickOpensProjectInBothModes(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof")
        saveMaterial(connection, projectId, "Tiles", budget="100")
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.geometry("1000x400+0+0")
        onOpen = Mock()
        chart = ProjectChartView(root, connection, lambda: None, onOpen)
        chart.pack(fill="both", expand=True)
        root.update()
        for stacked in (True, False):
            chart.stacked.set(stacked)
            root.update()
            tag = "stackedBudget" if stacked else f"project{projectId}Budget"
            left, top, right, bottom = chart.canvas.coords(chart.canvas.find_withtag(tag)[0])
            x = int((left + right) / 2 - chart.canvas.canvasx(0))
            y = int((top + bottom) / 2)
            chart.canvas.event_generate("<Motion>", x=x, y=y)
            chart.canvas.event_generate("<Button-1>", x=x, y=y)
            root.update()
            onOpen.assert_called_once_with(projectId)
            onOpen.reset_mock()

    def testMaterialBarClickOpensCorrectMaterialInBothModes(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof")
        first = saveMaterial(connection, projectId, "Tiles", budget="100")
        second = saveMaterial(connection, projectId, "Tiles", budget="100")
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.geometry("1000x400+0+0")
        onOpen = Mock()
        chart = ProjectDetailChartView(root, connection, projectId, onOpenTickets=onOpen)
        chart.groupSmall.set(False)
        chart.pack(fill="both", expand=True)
        root.update()
        for stacked in (True, False):
            chart.stacked.set(stacked)
            root.update()
            for identifier in (first, second):
                tag = "stackedBudget" if stacked else "materialBudget"
                item = next(item for item in chart.canvas.find_withtag(tag)
                            if f"materialItem{identifier}" in chart.canvas.gettags(item))
                left, top, right, bottom = chart.canvas.coords(item)
                x = int((left + right) / 2 - chart.canvas.canvasx(0))
                y = int((top + bottom) / 2)
                chart.canvas.event_generate("<Motion>", x=x, y=y)
                chart.canvas.event_generate("<Button-1>", x=x, y=y)
                root.update()
                root.after(550, root.quit)
                root.mainloop()
                onOpen.assert_called_once_with(identifier)
                onOpen.reset_mock()

    def testGroupedMaterialBarDoesNotOpenAnIndividualMaterial(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof")
        for name, budget in (("Main", "98"), ("Small", "1"), ("Other", "1")):
            saveMaterial(connection, projectId, name, budget=budget)
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.geometry("1000x400+0+0")
        onOpen = Mock()
        chart = ProjectDetailChartView(root, connection, projectId, onOpenTickets=onOpen)
        chart.pack(fill="both", expand=True)
        root.update()
        item = next(item for item in chart.canvas.find_withtag("stackedBudget")
                    if "materialGrouped" in chart.canvas.gettags(item))
        left, top, right, bottom = chart.canvas.coords(item)
        x = int((left + right) / 2 - chart.canvas.canvasx(0))
        y = int((top + bottom) / 2)
        chart.canvas.event_generate("<Motion>", x=x, y=y)
        chart.canvas.event_generate("<Button-1>", x=x, y=y)
        root.update()
        onOpen.assert_not_called()

    def testProjectChartLabelsSitCloseBelowBars(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof")
        saveMaterial(connection, projectId, "Tiles", budget="100")
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        for chart, name in ((ProjectChartView(root, connection, lambda: None), "Roof"),
                            (ProjectDetailChartView(root, connection, projectId), "Tiles")):
            for compact in (False, True):
                chart.compactX.set(compact)
                for stacked in (False, True):
                    chart.stacked.set(stacked)
                    with patch.object(chart.canvas, "winfo_width", return_value=1000), patch.object(
                            chart.canvas, "winfo_height", return_value=300):
                        chart.draw()
                    tag = "stackedBudget" if stacked else (
                        f"project{projectId}Budget" if name == "Roof" else "materialBudget")
                    bar = chart.canvas.bbox(chart.canvas.find_withtag(tag)[0])
                    label = (chart.canvas.find_withtag("compactName")[0] if compact else
                             next(item for item in chart.canvas.find_all()
                                  if chart.canvas.type(item) == "text"
                                  and chart.canvas.itemcget(item, "text") == name))
                    bounds = chart.canvas.bbox(label)
                    self.assertGreaterEqual(bounds[1], bar[3])
                    self.assertLessEqual(bounds[1] - bar[3], 4)
                    self.assertLessEqual(bounds[3], 300)
                    if not compact and name == "Roof":
                        status = next(item for item in chart.canvas.find_withtag(f"project{projectId}")
                                      if chart.canvas.type(item) == "text"
                                      and chart.canvas.itemcget(item, "text").startswith("Open"))
                        self.assertGreaterEqual(chart.canvas.bbox(status)[1], bounds[3])
                        self.assertLessEqual(chart.canvas.bbox(status)[1] - bounds[3], 3)

    def testProjectChartsAdaptSpacingToWindowAndItemCount(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof")
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        charts = (ProjectChartView(root, connection, lambda: None),
                  ProjectDetailChartView(root, connection, projectId))
        for chart in charts:
            chart.groupSmall.set(False)
            for stacked in (True, False):
                chart.stacked.set(stacked)
                def draw(count, width):
                    if isinstance(chart, ProjectChartView):
                        chart.rows = [(f"Item {i}", 0, 100, 0, 30, "Open", i + 1)
                                      for i in range(count)]
                    else:
                        chart.projectMetrics = (0, 100 * count, 0, 30)
                        chart.materialRows = [(f"Item {i}", 0, 100, 30, None) for i in range(count)]
                    with patch.object(chart.canvas, "winfo_width", return_value=width), patch.object(
                            chart.canvas, "winfo_height", return_value=300):
                        chart.draw()
                    tag = "stackedBudget" if stacked else (
                        "project1Budget" if isinstance(chart, ProjectChartView) else "materialBudget")
                    bar = chart.canvas.coords(chart.canvas.find_withtag(tag)[0])
                    secondTag = "stackedBudget" if stacked else (
                        "project2Budget" if isinstance(chart, ProjectChartView) else "materialBudget")
                    secondItems = chart.canvas.find_withtag(secondTag)
                    second = chart.canvas.coords(secondItems[1 if tag == secondTag else 0])
                    return ((second[0] + second[2] - bar[0] - bar[2]) / 2,
                            float(chart.canvas.cget("scrollregion").split()[2]),
                            bool(chart.canvas.find_withtag("compactName")))
                wide = draw(4, 1200)
                medium = draw(4, 700)
                narrow = draw(4, 550)
                crowded = draw(12, 550)
                self.assertFalse(wide[2])
                self.assertTrue(medium[2] and narrow[2] and crowded[2])
                self.assertGreater(medium[0], narrow[0])
                self.assertGreaterEqual(narrow[0], crowded[0])
                self.assertEqual(medium[1], 700)
                if stacked: self.assertEqual(narrow[1], 550)
                else: self.assertGreater(narrow[1], 550)
                self.assertGreater(crowded[1], 550)
                self.assertFalse(chart.compactX.get())
                self.assertFalse(draw(4, 1200)[2])
                chart.compactX.set(True)
                self.assertTrue(draw(4, 1200)[2])
                chart.compactX.set(False)

    def testProjectsChartKeepsLongLegendsScrollableWithoutMovingBars(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        identifiers = []
        for index in range(20):
            projectId = saveProject(connection, f"Long project name number {index}")
            saveMaterial(connection, projectId, "Material", budget="20")
            identifiers.append(projectId)
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        chart = ProjectChartView(root, connection, lambda: None)
        with patch.object(chart.canvas, "winfo_width", return_value=800), patch.object(
                chart.canvas, "winfo_height", return_value=200):
            chart.draw()
        self.assertEqual(len(chart.canvas.find_withtag("budgetPieLegend")), 20)
        region = tuple(map(float, chart.canvas.cget("scrollregion").split()))
        self.assertGreaterEqual(region[3], chart.canvas.bbox("budgetPie")[3])
        self.assertEqual(region[3], 200)
        self.assertGreater(region[2], 800)
        tag = f"project{identifiers[0]}"
        status = next(item for item in chart.canvas.find_withtag("compactName")
                      if tag in chart.canvas.gettags(item))
        self.assertLessEqual(chart.canvas.bbox(status)[3], 200)
        self.assertTrue(chart.canvas.tag_bind(tag, "<Button-1>"))

    def testProjectBarGroupingPreservesAmountsAndProgress(self):
        rows = [("Large", 9500, 900, 20, 1), ("Boundary", 300, 30, 40, 2),
                ("Varios", 100, 150, 20, 3), ("Small", 100, 50, 80, 4),
                ("Zero", 0, 75, 90, 5)]
        grouped = groupProjectBars(rows)
        self.assertEqual(grouped, [
            rows[0], rows[1], ("Varios (grouped)", 200, 275, 50, None)])
        self.assertEqual(groupProjectBars([("A", 0, 3, 10, 1), ("B", 0, 4, 90, 2)]),
                         [("A", 0, 3, 10, 1), ("B", 0, 4, 90, 2)])
        zeroGroup = groupProjectBars([("Large", 100, 0, 0, 1), ("A", 0, 3, 10, 2),
                                      ("B", 0, 4, 90, 3)])
        self.assertEqual(zeroGroup[-1], ("Varios", 0, 7, 50, None))

    def testProjectBarChartsGroupSmallSharesInBothModes(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        for kind in ("projects", "materials"):
            with self.subTest(kind=kind):
                connection = openDatabase(":memory:")
                self.addCleanup(connection.close)
                projectId = saveProject(connection, "Roof")
                targets = {}
                for name, budget, progress, spent in (
                        ("Large", "95", 10, 0), ("Boundary", "3", 30, 0),
                        ("Tiny", "1", 20, 150), ("Smaller", "1", 80, 50)):
                    target = saveProject(connection, name) if kind == "projects" else projectId
                    targets[name] = target
                    material = saveMaterial(connection, target, name, budget=budget, progress=progress)
                    if spent:
                        ticket = ensureTicket(connection, None)
                        saveTicketItems(connection, ticket, [
                            Item(name, unitPriceCents=spent, projectId=target,
                                 materialId=material, ticketId=ticket)])
                onOpen = Mock()
                chart = (ProjectChartView(root, connection, lambda: None, onOpen)
                         if kind == "projects" else ProjectDetailChartView(root, connection, projectId))
                for stacked in (False, True):
                    with self.subTest(stacked=stacked):
                        chart.stacked.set(stacked)
                        with patch.object(chart.canvas, "winfo_width", return_value=800), patch.object(
                                chart.canvas, "winfo_height", return_value=300):
                            chart.draw()
                        tag = "projectGrouped" if kind == "projects" else "material"
                        labels = [chart.canvas.itemcget(item, "text")
                                  for item in chart.canvas.find_withtag(tag)
                                  if chart.canvas.type(item) == "text"]
                        self.assertIn("Varios", labels)
                        self.assertNotIn("Tiny", labels)
                        self.assertNotIn("Smaller", labels)
                        if kind == "projects" or not stacked:
                            self.assertTrue(any("50%" in label for label in labels))
                        if kind == "projects":
                            self.assertFalse(chart.canvas.tag_bind("projectGrouped", "<Button-1>"))
                            self.assertTrue(chart.canvas.tag_bind(f"project{targets['Large']}", "<Button-1>"))
                        if stacked:
                            self.assertTrue(any(
                                "2 € / 2 €" in label
                                for label in labels))
                        else:
                            self.assertIn("2", labels)

    def testProjectGroupingControlsChangePiesAndBars(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        for kind in ("projects", "materials"):
            with self.subTest(kind=kind):
                connection = openDatabase(":memory:")
                self.addCleanup(connection.close)
                projectId = saveProject(connection, "Roof")
                for name, budget in (("Large", "95"), ("Boundary", "3"),
                                     ("Tiny", "1"), ("Smaller", "1")):
                    target = saveProject(connection, name) if kind == "projects" else projectId
                    saveMaterial(connection, target, name, budget=budget)
                chart = (ProjectChartView(root, connection, lambda: None)
                         if kind == "projects" else ProjectDetailChartView(root, connection, projectId))
                self.assertTrue(chart.groupSmall.get())
                self.assertEqual(chart.smallPercentageText.get(), "3")
                original = list(chart.rows if kind == "projects" else chart.materialRows)
                def labels():
                    pie = [chart.canvas.itemcget(item, "text")
                           for item in chart.canvas.find_withtag("budgetPieLegend")]
                    bars = [chart.canvas.itemcget(item, "text")
                            for item in chart.canvas.find_all()
                            if chart.canvas.type(item) == "text"]
                    return pie, [label.split(" · ")[0] for label in bars]
                with patch.object(chart.canvas, "winfo_width", return_value=800), patch.object(
                        chart.canvas, "winfo_height", return_value=300):
                    for stacked in (True, False):
                        chart.stacked.set(stacked)
                        chart.draw()
                        pie, bars = labels()
                        self.assertIn("Varios: 2.0%", pie)
                        self.assertIn("Varios", bars)
                        chart.groupSmallOption.invoke()
                        pie, bars = labels()
                        self.assertIn("Tiny: 1.0%", pie)
                        self.assertIn("Tiny", bars)
                        self.assertNotIn("Varios", bars)
                        chart.groupSmallOption.invoke()
                        chart.smallPercentageText.set("5")
                        chart.applySmallPercentage()
                        pie, bars = labels()
                        self.assertIn("Varios: 5.0%", pie)
                        self.assertNotIn("Boundary", bars)
                        chart.smallPercentageText.set("0")
                        chart.applySmallPercentage()
                        pie, bars = labels()
                        self.assertIn("Tiny: 1.0%", pie)
                        self.assertIn("Tiny", bars)
                        chart.smallPercentageText.set("3")
                        chart.applySmallPercentage()
                self.assertEqual(chart.rows if kind == "projects" else chart.materialRows, original)
                with patch("createChartControls.messagebox.showerror") as error:
                    for invalid in ("-1", "101", "NaN", "word"):
                        chart.smallPercentageText.set(invalid)
                        chart.applySmallPercentage()
                        self.assertEqual(chart.smallPercentageText.get(), "3")
                    self.assertEqual(error.call_count, 4)
                chart.smallPercentageText.set("2,5")
                chart.applySmallPercentage()
                self.assertEqual(chart.groupPercentage.get(), "2.5")
                chart.destroy()

    def testProjectBudgetPiesHandleZeroBudgetsAndRefresh(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        projectId = saveProject(connection, "Roof")
        materialId = saveMaterial(connection, projectId, "Tiles", budget="0")
        charts = (
            ProjectChartView(root, connection, lambda: None),
            ProjectDetailChartView(root, connection, projectId))
        for chart in charts:
            self.assertFalse(chart.canvas.find_withtag("budgetPieSlice"))
            self.assertIn("No budget to show.", [
                chart.canvas.itemcget(item, "text")
                for item in chart.canvas.find_withtag("budgetPie")
                if chart.canvas.type(item) == "text"])
        saveMaterial(connection, projectId, "Tiles", identifier=materialId, budget="100")
        for chart, name in zip(charts, ("Roof", "Tiles")):
            chart.refresh()
            slices = chart.canvas.find_withtag("budgetPieSlice")
            self.assertEqual(len(slices), 1)
            self.assertEqual(chart.canvas.type(slices[0]), "oval")
            self.assertEqual([
                chart.canvas.itemcget(item, "text")
                for item in chart.canvas.find_withtag("budgetPieLegend")],
                [f"{name}: 100.0%"])

    def testProjectBudgetPieKeepsLongLegendsScrollable(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        projectId = saveProject(connection, "Roof")
        for index in range(30):
            saveMaterial(connection, projectId, f"Long material name number {index}", budget="1")
        chart = ProjectDetailChartView(root, connection, projectId)
        with patch.object(chart.canvas, "winfo_width", return_value=800), patch.object(
                chart.canvas, "winfo_height", return_value=200):
            chart.draw()
        self.assertEqual(len(chart.canvas.find_withtag("budgetPieLegend")), 30)
        pie = chart.canvas.bbox("budgetPie")
        region = tuple(map(float, chart.canvas.cget("scrollregion").split()))
        self.assertEqual(region[3], 200)
        self.assertGreaterEqual(region[3], pie[3])
        comparison = chart.canvas.bbox("material")
        self.assertLess(pie[2], comparison[0])
        self.assertFalse(chart.canvas.cget("yscrollcommand"))

    def testProjectDetailChartDrawsBudgetSpentPerMaterial(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof", "100,00", progress=30)
        productId = saveProduct(connection, "Tile", "m2", "10,00")
        materialId = saveMaterial(
            connection, projectId, "Tiles",
            productId=productId, totalUnits="2", unit="m2",
            budget="20,00", progress=30)
        ticketId = ensureTicket(connection, None)
        saveTicketItems(connection, ticketId, [
            Item(
                "Tile", "m2", 1000, "1",
                projectId=projectId, productId=productId,
                ticketId=ticketId)])
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        chart = ProjectDetailChartView(
            root, connection, projectId)
        self.assertTrue(chart.stacked.get())
        self.assertTrue(chart.canvas.find_withtag("stackedProgress"))
        chart.stacked.set(False)
        chart.draw()
        self.assertEqual(
            chart.materialRows, [("Tiles", 2000, 1000, 30, materialId)])
        self.assertTrue(chart.canvas.find_withtag("materialBudget"))
        self.assertTrue(chart.canvas.find_withtag("materialSpent"))
        self.assertIn("30%", [
            chart.canvas.itemcget(item, "text")
            for item in chart.canvas.find_all() if chart.canvas.type(item) == "text"])
        for percentage in (30, 0, 100):
            saveMaterial(
                connection, projectId, "Tiles", identifier=materialId,
                progress=percentage)
            chart.refresh()
            self.assertEqual(
                chart.materialRows, [("Tiles", 2000, 1000, percentage, materialId)])
            for stacked in (False, True):
                with self.subTest(progress=percentage, stacked=stacked):
                    chart.stacked.set(stacked)
                    chart.canvas.delete("all")
                    chart.drawMaterials(0, 0, 240, 150)
                    budget = chart.canvas.coords(chart.canvas.find_withtag(
                        "stackedBudget" if stacked else "materialBudget")[0])
                    spent = chart.canvas.coords(chart.canvas.find_withtag(
                        "stackedSpent" if stacked else "materialSpent")[0])
                    self.assertGreater(spent[1], budget[1])
                    progress = chart.canvas.coords(chart.canvas.find_withtag(
                        "stackedProgress" if stacked else "materialProgress")[0])
                    self.assertAlmostEqual(
                        progress[1],
                        budget[3] - (budget[3] - budget[1]) * percentage / 100)
                    self.assertNotEqual(progress[1], spent[1])
                    if stacked:
                        self.assertEqual(progress[1], progress[3])
                        self.assertLessEqual(float(chart.canvas.itemcget(
                            chart.canvas.find_withtag("stackedProgress")[0], "width")), 2)
                    else:
                        self.assertIn(f"{percentage}%", [
                            chart.canvas.itemcget(item, "text")
                            for item in chart.canvas.find_withtag("material")
                            if chart.canvas.type(item) == "text"])

    def testProjectDetailChartUsesEachMaterialsProgress(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        projectId = saveProject(connection, "Roof")
        tiles = saveMaterial(connection, projectId, "Tiles", budget="20", progress=30)
        glue = saveMaterial(connection, projectId, "Glue", budget="10", progress=80)
        chart = ProjectDetailChartView(root, connection, projectId)
        self.assertEqual(
            chart.materialRows, [("Tiles", 2000, 0, 30, tiles), ("Glue", 1000, 0, 80, glue)])
        for stacked in (True, False):
            chart.stacked.set(stacked)
            chart.canvas.delete("all")
            chart.drawMaterials(0, 0, 480, 150)
            budgets = chart.canvas.find_withtag("stackedBudget" if stacked else "materialBudget")
            markers = chart.canvas.find_withtag("stackedProgress" if stacked else "materialProgress")
            self.assertEqual(len(markers), 2)
            for budgetId, markerId, progress in zip(budgets, markers, (30, 80)):
                budget = chart.canvas.coords(budgetId)
                marker = chart.canvas.coords(markerId)
                self.assertAlmostEqual(
                    marker[1], budget[3] - (budget[3] - budget[1]) * progress / 100)

    def testProjectDetailChartsShowProgressWithOverspending(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof", "100")
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        chart = ProjectDetailChartView(root, connection, projectId)
        chart.materialRows = [("Tiles", 10000, 15000, 100, None)]
        chart.stacked.set(True)
        chart.canvas.delete("all")
        chart.drawMaterials(0, 0, 240, 150)
        budget = chart.canvas.coords(chart.canvas.find_withtag("stackedBudget")[0])
        spent = chart.canvas.coords(chart.canvas.find_withtag("stackedSpent")[0])
        self.assertLess(spent[1], budget[1])
        progress = chart.canvas.coords(chart.canvas.find_withtag("stackedProgress")[0])
        self.assertEqual(progress[1], budget[1])
        chart.stacked.set(False)
        chart.canvas.delete("all")
        chart.drawMaterials(0, 0, 240, 150)
        self.assertTrue(chart.canvas.find_withtag("materialBudget"))
        self.assertTrue(chart.canvas.find_withtag("materialProgress"))
        self.assertTrue(chart.canvas.find_withtag("materialOver"))
        spent = chart.canvas.coords(chart.canvas.find_withtag("materialSpent")[0])
        over = chart.canvas.coords(chart.canvas.find_withtag("materialOver")[0])
        self.assertEqual((over[0], over[2]), (spent[0], spent[2]))
        self.assertFalse(chart.canvas.find_withtag("stackedProgress"))
        chart.materialRows = [("Unbudgeted", 0, 15000, 0, None)]
        chart.stacked.set(True)
        chart.canvas.delete("all")
        chart.drawMaterials(0, 0, 240, 150)
        budget = chart.canvas.coords(chart.canvas.find_withtag("stackedBudget")[0])
        spent = chart.canvas.coords(chart.canvas.find_withtag("stackedSpent")[0])
        self.assertEqual(budget[1], budget[3])
        self.assertLess(spent[1], budget[1])
        progress = chart.canvas.coords(chart.canvas.find_withtag("stackedProgress")[0])
        self.assertEqual(progress[1], budget[3])

    def testMaterialsTableShowsBudgetThenInformationalQuantityAndUnit(self):
        connection = openDatabase(":memory:")
        self.addCleanup(connection.close)
        projectId = saveProject(connection, "Roof")
        productId = saveProduct(
            connection, "Tile", "m2", "10,00", "Builder")
        saveMaterial(
            connection, projectId, "Tiles",
            productId=productId, totalUnits="2", unit="m2")
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        view = ProjectMaterialsView(
            root, connection, projectId, lambda: None)
        self.assertEqual(
            view.table["columns"],
            ("material", "budget", "quantity", "unitPrice", "units", "wasted",
             "remaining", "spentPercent", "progress", "lines"))
        values = view.table.item(str(1), "values")
        self.assertEqual(
            (values[0], values[1], values[2], values[3], values[4]),
            ("Tiles", formatAmount(2000), "2",
             formatAmount(1000), "m2"))

    def testProductionCodeHasNoTaskDomainTerm(self):
        root = Path(__file__).resolve().parents[1]
        migrationFile = root / "code" / "database" / "upgradeExpenseDatabase.py"
        offenders = []
        for path in root.rglob("*.py"):
            if (path.name.startswith("test")
                    or path == migrationFile
                    or "tests" in path.parts
                    or "__pycache__" in path.parts):
                continue
            text = path.read_text(encoding="utf-8")
            import re
            if re.search(r"\btask\b", text, re.IGNORECASE):
                offenders.append(path.name)
        self.assertEqual(offenders, [])


class TestTableEditing(unittest.TestCase):
    def setUp(self):
        self.connection = openDatabase(":memory:")
        self.addCleanup(self.connection.close)
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.projectId = saveProject(self.connection, "Roof")

    def createViews(self):
        return [
            ProjectsView(self.root, self.connection, lambda: None, lambda identifier: None),
            ProjectMaterialsView(self.root, self.connection, self.projectId, lambda: None),
            ProductsView(self.root, self.connection, lambda: None),
            SuppliersView(self.root, self.connection, lambda: None),
            TicketsView(self.root, self.connection, lambda: None)]

    def testBudgetHeaderShowsTotalInsteadOfDates(self):
        from Expenses import Application
        period = self.connection.execute(
            "INSERT INTO category_budget_periods "
            "(startDate, endDate, name, autoEnd) "
            "VALUES ('2026-01-01', '2026-12-31', 'Year', 0)").lastrowid
        for category, cents in (
                (DEFAULT_CATEGORIES[0], 1200),
                (DEFAULT_CATEGORIES[1], 2300)):
            self.connection.execute(
                "INSERT INTO category_budgets "
                "(category, budgetPeriodId, cents) VALUES (?, ?, ?)",
                (category, period, cents))
        self.connection.commit()
        app = Application(self.root, self.connection)
        heading = app.availableConcepts.heading(
            f"budget{period}", "text")
        self.assertIn("Year · 35,00 €", heading)
        self.assertNotIn("2026-01-01", heading)

    def testSupercategoryAxisDefaultsToOneHundredAndEditsOnClick(self):
        from showExpenseCategories import ExpenseCategoryChart
        chart = ExpenseCategoryChart(self.root)
        chart.pack(fill="both", expand=True)
        self.root.geometry("700x400")
        self.root.deiconify()
        chart.categoryTypes = {"Expense": "Fix"}
        chart.monthIncome = {"2026-01": 10000}
        chart.setRows(
            [("2026-01", {"Expense": 12500})], ["Expense"])
        chart.supercategoryMode.set(True)
        chart.changeCategoryMode()
        self.root.update()
        self.assertEqual(chart.axisMaximumText.get(), "100%")
        maximum = chart.axis.find_withtag("axis-maximum")[0]
        left, top, right, bottom = chart.axis.bbox(maximum)
        chart.axis.event_generate(
            "<Button-1>",
            x=(left + right) // 2, y=(top + bottom) // 2)
        self.root.update()
        self.assertEqual(str(chart.axisMaximumEntry.winfo_manager()), "place")
        bars = chart.chart.find_withtag("axis-clipped")
        self.assertTrue(bars)
        self.assertGreaterEqual(min(chart.chart.coords(item)[1] for item in bars), 12)
        chart.axisMaximumText.set("150,5%")
        chart.applyAxisMaximum()
        self.assertEqual(chart.axisMaximumOverride, 150.5)
        self.assertEqual(chart.axis.itemcget(chart.axis.find_withtag("axis-maximum")[0], "text"), "150.5%")
        chart.axisMaximumText.set("invalid")
        with patch("tkinter.messagebox.showerror") as error:
            chart.applyAxisMaximum()
        error.assert_called_once()
        self.assertEqual(chart.axisMaximumText.get(), "150.5%")
        chart.axisMaximumText.set("nan")
        with patch("tkinter.messagebox.showerror") as error:
            chart.applyAxisMaximum()
        error.assert_called_once()
        self.assertEqual(chart.axisMaximumOverride, 150.5)
        chart.supercategoryMode.set(False)
        chart.changeCategoryMode()
        chart.supercategoryMode.set(True)
        chart.changeCategoryMode()
        self.assertEqual(chart.axisMaximumText.get(), "150.5%")
        chart.resetAxisMaximum()
        self.assertEqual(chart.axisMaximumText.get(), "100%")

    def testExpenseChartSavedModeShowsOneProfitColoredBar(self):
        from showExpenseCategories import ExpenseCategoryChart
        chart = ExpenseCategoryChart(self.root)
        chart.pack(fill="both", expand=True)
        chart.categoryTypes = {
            "Rent": "Fix", "Food": "Variable", "Invest": "Saved"}
        chart.monthIncome = {"2026-01": 10000}
        chart.setRows(
            [("2026-01", {
                "Rent": 5000, "Food": 2000, "Invest": 1000})],
            ["Rent", "Food", "Invest"])
        chart.savedOption.invoke()
        self.assertEqual(
            chart.displayCategories,
            ["Rent", "Food", "Invest", "Saved"])
        self.assertEqual(
            dict(chart.displayRows)["2026-01"], {
                "Rent": 5000, "Food": 2000,
                "Invest": 1000, "Saved": 3000})
        self.assertEqual(
            chart.monthTooltipText("2026-01"),
            "2026-01\nIncome: 100,00 €"
            "\nSpent: 80,00 €"
            "\nSaved: 20,00 €")
        self.assertEqual(chart.color("Saved", 0), "#4875c1")
        self.assertEqual(
            len(chart.chart.find_withtag("category-bar")), 4)
        chart.savedOption.invoke()
        self.assertFalse(chart.savedMode.get())
        self.assertEqual(
            chart.displayCategories,
            ["Rent", "Food", "Invest"])
        self.assertNotIn(
            "Saved", dict(chart.displayRows)["2026-01"])

    def testGeneralChartMonthLabelShowsFinancialSummary(self):
        from showMonthlySummary import MonthlyChart
        chart = MonthlyChart(self.root)
        chart.pack(fill="both", expand=True)
        chart.setRows([("2026-01", 10000, 7500)])
        self.root.update()
        monthLabel = chart.chart.find_withtag("month-label")[0]
        bindings = chart.chart.tag_bind(monthLabel, "<Enter>")
        self.assertTrue(bindings)

    def testSavedChartAxisIncludesPositiveAndNegativeExtremes(self):
        from showExpenseCategories import ExpenseCategoryChart
        chart = ExpenseCategoryChart(self.root)
        chart.pack(fill="both", expand=True)
        chart.groupSmall.set(False)
        chart.mode.set("columns")
        chart.categoryTypes = {"Rent": "Fix", "Food": "Variable"}
        chart.monthIncome = {
            "2026-01": 10000, "2026-02": 10000}
        chart.setRows([
            ("2026-01", {"Rent": 4000, "Food": 2000}),
            ("2026-02", {"Rent": 12000, "Food": 4000}),
        ], ["Rent", "Food"])
        chart.savedOption.invoke()
        self.root.update()
        labels = [
            chart.axis.itemcget(item, "text")
            for item in chart.axis.find_all()
            if chart.axis.type(item) == "text"]
        self.assertIn("50,00 €", labels)
        self.assertIn("-5,00 €", labels)
        savedBars = [
            item for item in chart.chart.find_withtag("category-bar")
            if chart.barDetails[item][3] == "Saved"]
        self.assertEqual(len(savedBars), 2)
        self.assertTrue(all(
            chart.chart.coords(item)[3]
            > chart.chart.coords(item)[1]
            for item in savedBars))

    def testStackedNegativeSavedDrawsBelowZeroWithTooltip(self):
        from showExpenseCategories import ExpenseCategoryChart
        chart = ExpenseCategoryChart(self.root)
        chart.pack(fill="both", expand=True)
        chart.groupSmall.set(False)
        chart.mode.set("stacked")
        chart.categoryTypes = {
            "Rent": "Fix", "Food": "Variable"}
        chart.monthIncome = {"2026-01": 10000}
        chart.setRows([
            ("2026-01", {"Rent": 12000, "Food": 1000}),
        ], ["Rent", "Food"])
        chart.savedOption.invoke()
        self.root.update()
        savedBars = [
            item for item in chart.chart.find_withtag("category-bar")
            if chart.barDetails[item][3] == "Saved"]
        self.assertEqual(len(savedBars), 1)
        x1, y1, x2, y2 = chart.chart.coords(savedBars[0])
        self.assertGreaterEqual(y2 - y1, 6)
        self.assertIn(
            "saved-negative",
            chart.chart.gettags(savedBars[0]))
        self.assertEqual(
            chart.barDetails[savedBars[0]][1], -3000)

    def testSavedChartAxisIgnoresOutlierCategoryAndSaved(self):
        from showExpenseCategories import (
            ExpenseCategoryChart, comfortableAxisMaximum)
        self.assertLess(
            comfortableAxisMaximum([1000, 1100, 1200, 12000]),
            12000)
        chart = ExpenseCategoryChart(self.root)
        chart.pack(fill="both", expand=True)
        chart.groupSmall.set(False)
        chart.mode.set("columns")
        chart.monthIncome = {"2026-01": 1000}
        chart.categoryTypes = {
            "A": "Fix", "B": "Variable", "C": "Variable"}
        chart.setRows(
            [("2026-01", {"A": 1000, "B": 1100, "C": 12000})],
            ["A", "B", "C"])
        chart.savedOption.invoke()
        self.assertLess(
            parseBankAmount(chart.axisMaximumText.get()), 12000)

    def testUnstackedExpenseBarsJoinWithoutBudget(self):
        from showExpenseCategories import ExpenseCategoryChart
        chart = ExpenseCategoryChart(self.root)
        chart.pack(fill="both", expand=True)
        chart.groupSmall.set(False)
        chart.mode.set("columns")
        chart.setRows(
            [("2026-01", {
                "Food": 1000, "Transport": 0, "Rent": 1000})],
            ["Food", "Transport", "Rent"])
        self.root.geometry("700x400")
        self.root.deiconify()
        self.root.update()
        bars = [
            chart.chart.coords(item)
            for item in chart.chart.find_withtag("category-bar")]
        bars.sort(key=lambda bounds: bounds[0])
        self.assertEqual(len(bars), 2)
        self.assertLess(bars[0][2], bars[1][0])

    def testExpenseChartModeUsesPopupWithCheeseView(self):
        from showExpenseCategories import ExpenseCategoryChart
        chart = ExpenseCategoryChart(self.root)
        chart.pack(fill="both", expand=True)
        chart.groupSmall.set(False)
        chart.setRows(
            [("2026-01", {"Food": 1000, "Rent": 3000})],
            ["Food", "Rent"])
        self.assertIsInstance(
            chart.stackedControl, ttk.Combobox)
        self.assertEqual(
            tuple(chart.stackedControl.cget("values")),
            ("Stacked", "Unstacked", "Cheese"))
        controls = chart.chartControls.pack_slaves()
        self.assertLess(
            controls.index(chart.stackedControl),
            controls.index(chart.groupSmallOption))
        chart.stackedControl.set("Cheese")
        chart.stackedControl.event_generate(
            "<<ComboboxSelected>>")
        self.assertEqual(chart.mode.get(), "cheese")
        self.assertEqual(
            len(chart.chart.find_withtag("cheese-slice")), 2)

    def testProductMaterialImpactCanUpdateLinkedBudget(self):
        productId = saveProduct(
            self.connection, "Tile", "m2", "10")
        saveMaterial(
            self.connection, self.projectId, "Tiles",
            productId=productId, totalUnits="2")
        view = ProductsView(
            self.root, self.connection, lambda: None)
        with patch.object(
                view.table, "bbox",
                return_value=(0, 0, 180, 22)), patch.object(
                view, "confirmProductUsage",
                return_value="update") as confirm:
            view.startEdit(str(productId), "unitPrice")
            self.setEditorText(view, "12")
            self.assertTrue(view.finishEdit())
        self.assertEqual(
            confirm.call_args.args[2], [])
        self.assertEqual(
            len(confirm.call_args.args[3]), 1)
        material = materialRows(
            self.connection, self.projectId)[0]
        self.assertEqual(material.budgetCents, 2400)

    def testProductImpactTableSeparatesTicketAndMaterialLines(self):
        from manageProducts import productMaterialUsageRows, productRows
        from projectTickets.showProductDialogs import (
            buildProductImpactTable)
        productId = saveProduct(
            self.connection, "Tile", "m2", "10",
            "Builder")
        saveMaterial(
            self.connection, self.projectId, "Tiles",
            productId=productId, totalUnits="2")
        frame = ttk.Frame(self.root)
        table = buildProductImpactTable(
            frame,
            {
                "concept": "Tile v2",
                "magnitude": "m2",
                "unitPrice": "12",
                "supplier": "Builder"},
            [],
            productMaterialUsageRows(
                self.connection, productId))
        self.assertIn("type", table["columns"])
        item = table.get_children()[0]
        self.assertEqual(table.set(item, "type"), "Material")
        self.assertEqual(
            table.set(item, "budgetMode"), "Automatic")
        self.assertEqual(table.set(item, "total"), "24,00 €")

    def testProductImpactWindowKeepsActionsVisibleOnLaptop(self):
        from manageProducts import productMaterialUsageRows, productRows
        from projectTickets.showProductDialogs import (
            showProductEditImpactDecision)
        product = saveProduct(
            self.connection, "Tile", "m2", "10")
        saveMaterial(
            self.connection, self.projectId, "Tiles",
            productId=product, totalUnits="2")
        linked = next(
            row for row in productRows(self.connection)
            if row.identifier == product)
        visible = {}
        def inspectDialog():
            dialog = next(
                child for child in self.root.winfo_children()
                if isinstance(child, tk.Toplevel))
            dialog.update_idletasks()
            buttons = []
            def collect(widget):
                for child in widget.winfo_children():
                    if isinstance(child, ttk.Button):
                        buttons.append(child)
                    collect(child)
            collect(dialog)
            update = next(
                button for button in buttons
                if button.cget("text") == "Update all lines")
            visible["bottom"] = (
                update.winfo_y() + update.winfo_height()
                <= dialog.winfo_height())
            visible["right"] = (
                update.winfo_x() + update.winfo_width()
                <= dialog.winfo_width())
            update.invoke()
        with patch.object(
                tk.Toplevel, "winfo_screenheight",
                return_value=720), patch.object(
                tk.Toplevel, "winfo_screenwidth",
                return_value=1280):
            self.root.after(100, inspectDialog)
            choice = showProductEditImpactDecision(
                self.root, linked,
                {
                    "concept": "Tile v2",
                    "magnitude": "m2",
                    "unitPrice": "12",
                    "supplier": ""},
                [],
                productMaterialUsageRows(
                    self.connection, product))
        self.assertEqual(choice, "update")
        self.assertTrue(visible["bottom"])
        self.assertTrue(visible["right"])

    def testCategoryTypeAndMergeColumns(self):
        from Expenses import Application
        app = Application(self.root, self.connection)
        table = app.availableConcepts
        self.assertIn("type", table["columns"])
        self.assertNotIn("merged", table["displaycolumns"])
        category = next(
            item for item in table.get_children()
            if item != "__new"
            and table.set(item, "name") == DEFAULT_CATEGORIES[0])
        table.selection_set(category)
        app.toggleCategoryMerges()
        self.assertIn("merged", table["displaycolumns"])
        category = next(
            item for item in table.get_children()
            if item != "__new"
            and table.set(item, "name") == DEFAULT_CATEGORIES[0])
        table.selection_set(category)
        with patch.object(
                table, "bbox",
                return_value=(0, 0, 100, 22)):
            app.openCategoryType(category)
        self.root.update()
        self.assertEqual(
            str(app.categoryTypeEditor.winfo_manager()), "place")
        app.categoryTypeValue.set("f")
        self.assertEqual(
            app.moveCategoryTypeEdit(), "break")
        self.assertEqual(table.set(category, "type"), "Fix")
        self.assertEqual(
            self.connection.execute(
                "SELECT categoryType FROM concepts WHERE name = ?",
                (DEFAULT_CATEGORIES[0],)).fetchone(),
            ("Fix",))
        with patch.object(
                table, "bbox",
                return_value=(0, 0, 100, 22)):
            app.openCategoryType(category)
        app.categoryTypeValue.set("v")
        self.assertTrue(app.finishCategoryType())
        self.assertEqual(
            table.set(category, "type"), "Variable")
        self.assertEqual(
            str(app.categoryTypeEditor.cget("state")),
            "normal")
        target = next(
            row for row in app.categoryNames
            if row != DEFAULT_CATEGORIES[0])
        with patch.object(
                table, "bbox",
                return_value=(0, 0, 120, 22)):
            app.openCategoryMerge(category)
        self.root.update()
        self.assertEqual(
            str(app.categoryMergeEditor.winfo_manager()),
            "place")
        app.categoryMergeValue.set(target)
        self.assertTrue(app.finishCategoryMerge())
        self.assertEqual(
            self.connection.execute(
                "SELECT target FROM category_merges "
                "WHERE member = ?",
                (DEFAULT_CATEGORIES[0],)).fetchone(),
            (target,))
        refreshedCategory = next(
            item for item in table.get_children()
            if item != "__new"
            and table.set(item, "name") == DEFAULT_CATEGORIES[0])
        self.assertEqual(
            table.set(refreshedCategory, "merged"), target)
        with patch.object(
                table, "bbox",
                return_value=(0, 0, 120, 22)):
            app.openCategoryMerge(refreshedCategory)
        app.categoryMergeValue.set("")
        self.assertTrue(app.finishCategoryMerge())
        self.assertIsNone(
            self.connection.execute(
                "SELECT target FROM category_merges "
                "WHERE member = ?",
                (DEFAULT_CATEGORIES[0],)).fetchone())

    def setEditorText(self, view, text):
        view.editor.delete(0, "end")
        view.editor.insert(0, text)

    def testProjectDragProgressSortAndReopen(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "projects.sqlite3"
            connection = openDatabase(path)
            zebra = saveProject(connection, "Zebra")
            alpha = saveProject(connection, "Alpha")
            zulu = saveProject(connection, "Zulu")
            for identifier, progress in ((zebra, 2), (alpha, 90), (zulu, 10)):
                saveMaterial(connection, identifier, "Material", budget="10", progress=progress)
            view = ProjectsView(self.root, connection, Mock(), Mock())
            view.pack(fill="both", expand=True)
            self.root.geometry("1200x500")
            self.root.deiconify()
            self.root.update()
            self.assertEqual(view.table.get_children()[:3], (str(zebra), str(alpha), str(zulu)))
            view.tableFilter.text.set("z")
            self.root.update()
            start = view.table.bbox(str(zulu), "project")
            target = view.table.bbox(str(zebra), "project")
            x = start[0] + 10
            view.table.event_generate("<ButtonPress-1>", x=x, y=start[1] + start[3] // 2)
            view.table.event_generate("<B1-Motion>", x=x, y=target[1] + target[3] // 2)
            view.table.event_generate("<ButtonRelease-1>", x=x, y=target[1] + target[3] // 2)
            self.root.update()
            view.tableFilter.text.set("")
            self.assertEqual(view.table.get_children()[:3], (str(zulu), str(alpha), str(zebra)))
            self.assertEqual(list(assignmentOptions(connection)), ["Zulu", "Alpha", "Zebra"])
            self.assertEqual([row[0] for row in loadProjectChartRows(connection)], ["Zulu", "Alpha", "Zebra"])
            view.tableFilter.sort("progress")
            self.assertEqual(view.table.get_children()[:3], (str(zebra), str(zulu), str(alpha)))
            bounds = view.table.bbox(str(zebra), "progress")
            view.table.event_generate("<ButtonPress-1>", x=bounds[0] + 5, y=5)
            view.table.event_generate("<ButtonRelease-1>", x=bounds[0] + 5, y=5)
            finished = tk.BooleanVar(master=self.root, value=False)
            self.root.after(450, lambda: finished.set(True))
            self.root.wait_variable(finished)
            self.assertEqual(view.table.get_children()[:3], (str(alpha), str(zulu), str(zebra)))
            view.destroy()
            connection.close()
            connection = openDatabase(path)
            try:
                reopened = ProjectsView(self.root, connection, Mock(), Mock())
                self.assertEqual(reopened.table.get_children()[:3], (str(alpha), str(zulu), str(zebra)))
                self.assertEqual(reopened.orderChoice.get(), "OrderByProgressDescending")
                self.assertEqual(list(assignmentOptions(connection)), ["Alpha", "Zulu", "Zebra"])
                tickets = TicketsView(self.root, connection, Mock())
                self.assertEqual(list(tickets.projects), ["Alpha", "Zulu", "Zebra"])
                tickets.destroy()
                newProject = saveProject(connection, "A new project")
                reopened.tableFilter.sort("project")
                self.assertEqual(reopened.table.get_children()[:4],
                                 (str(zulu), str(alpha), str(zebra), str(newProject)))
                with self.assertRaises(ValueError):
                    saveProjectOrder(connection, [zebra, alpha])
                self.assertEqual([row[0] for row in projectRows(connection)],
                                 [zulu, alpha, zebra, newProject])
                reopened.destroy()
            finally:
                connection.close()
            connection = openDatabase(path)
            try:
                self.assertEqual([row[0] for row in projectRows(connection)],
                                 [zulu, alpha, zebra, newProject])
            finally:
                connection.close()

    def testDraggingProgressOrderCreatesNewManualOrder(self):
        middle = saveProject(self.connection, "Alpha")
        last = saveProject(self.connection, "Zulu")
        for identifier, progress in ((self.projectId, 20), (middle, 90), (last, 10)):
            saveMaterial(self.connection, identifier, "Material", budget="10", progress=progress)
        view = ProjectsView(self.root, self.connection, Mock(), Mock())
        view.pack(fill="both", expand=True)
        self.root.geometry("1200x500")
        self.root.deiconify()
        self.root.update()
        view.tableFilter.sort("progress")
        self.root.update()
        self.assertEqual(view.table.get_children()[:3], (str(last), str(self.projectId), str(middle)))
        start = view.table.bbox(str(middle), "project")
        target = view.table.bbox(str(last), "project")
        x = start[0] + 10
        view.table.event_generate("<ButtonPress-1>", x=x, y=start[1] + start[3] // 2)
        view.table.event_generate("<B1-Motion>", x=x, y=target[1] + target[3] // 2)
        view.table.event_generate("<ButtonRelease-1>", x=x, y=target[1] + target[3] // 2)
        self.root.update()
        self.assertEqual(view.orderChoice.get(), "OrderByTime")
        self.assertEqual([row[0] for row in projectRows(self.connection)],
                         [middle, last, self.projectId])
        view.tableFilter.sort("progress")
        view.changeProjectOrder("manual")
        self.assertEqual(view.table.get_children()[:3], (str(middle), str(last), str(self.projectId)))

    def testProjectOrderChoicePersistsAndRestoresManualOrder(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "projects.sqlite3"
            connection = openDatabase(path)
            first = saveProject(connection, "Zebra")
            second = saveProject(connection, "Alpha")
            third = saveProject(connection, "Middle")
            materials = {}
            for identifier, progress in ((first, 10), (second, 90), (third, 2)):
                materials[identifier] = saveMaterial(connection, identifier, "Material", budget="10", progress=progress)
            saveProjectOrder(connection, [second, first, third])
            view = ProjectsView(self.root, connection, Mock(), Mock())
            view.pack(fill="both", expand=True)
            self.root.deiconify()
            self.root.update()
            self.assertEqual(view.orderChoice.get(), "OrderByTime")
            self.assertEqual(tuple(view.orderChoice.cget("values")),
                             ("OrderByTime", "OrderByStatus", "OrderByProgressDescending"))
            controls = view.tabControls.pack_slaves()
            self.assertEqual(controls[controls.index(view.orderChoice) - 1].cget("text"),
                             "Delete projects")
            summary = controls[controls.index(view.orderChoice) + 1]
            self.assertEqual(str(summary.cget("textvariable")), str(view.summary))
            view.orderChoice.set("OrderByStatus")
            view.orderChoice.event_generate("<<ComboboxSelected>>")
            self.assertEqual(view.table.get_children()[:3], (str(third), str(first), str(second)))
            self.assertEqual([row[0] for row in loadProjectChartRows(connection)],
                             ["Middle", "Zebra", "Alpha"])
            view.destroy()
            connection.close()
            connection = openDatabase(path)
            view = ProjectsView(self.root, connection, Mock(), Mock())
            view.pack(fill="both", expand=True)
            self.root.update()
            self.assertEqual(view.orderChoice.get(), "OrderByStatus")
            self.assertEqual(view.table.get_children()[:3], (str(third), str(first), str(second)))
            saveMaterial(connection, second, "Material", identifier=materials[second], progress=0)
            view.refresh()
            self.assertEqual(view.table.get_children()[:3], (str(second), str(third), str(first)))
            view.orderChoice.set("OrderByTime")
            view.orderChoice.event_generate("<<ComboboxSelected>>")
            self.assertEqual(view.table.get_children()[:3], (str(second), str(first), str(third)))
            view.destroy()
            connection.close()
            connection = openDatabase(path)
            try:
                view = ProjectsView(self.root, connection, Mock(), Mock())
                self.assertEqual(view.orderChoice.get(), "OrderByTime")
                self.assertEqual(view.table.get_children()[:3], (str(second), str(first), str(third)))
                view.tableFilter.sort("progress", descending=True)
                self.assertEqual(view.orderChoice.get(), "OrderByProgressDescending")
                self.assertEqual(view.table.get_children()[:3], (str(first), str(third), str(second)))
                view.destroy()
            finally:
                connection.close()

    def testProjectOrderChoiceRestoresPreviousSelectionWhenSavingFails(self):
        view = ProjectsView(self.root, self.connection, Mock(), Mock())
        view.orderChoice.set("OrderByStatus")
        with patch("showProjects.saveProjectOrderMode", side_effect=sqlite3.OperationalError("locked")), patch(
                "showProjects.messagebox.showerror") as error:
            view.selectProjectOrder()
        error.assert_called_once()
        self.assertEqual(view.orderChoice.get(), "OrderByTime")
        view.orderChoice.set("OrderByStatus")
        with patch.object(view, "finishEdit", return_value=False):
            view.selectProjectOrder()
        self.assertEqual(view.orderChoice.get(), "OrderByTime")

    def testMaterialProgressEditUpdatesProjectAndStatusOrder(self):
        first = saveMaterial(self.connection, self.projectId, "FIRST", budget="25")
        second = saveMaterial(self.connection, self.projectId, "SECOND", budget="75", progress=50)
        view = ProjectMaterialsView(self.root, self.connection, self.projectId, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)):
            view.startEdit(str(first), "progress")
            self.setEditorText(view, "100%")
            self.assertTrue(view.finishEdit())
        self.assertEqual(tuple(view.orderChoice.cget("values")), ("OrderByTime", "OrderByStatus"))
        self.assertEqual(view.orderChoice.get(), "OrderByTime")
        controls = view.tabControls.pack_slaves()
        self.assertEqual(controls[controls.index(view.orderChoice) - 1].cget("text"), "Delete materials")
        self.assertEqual(str(controls[controls.index(view.orderChoice) + 1].cget("textvariable")), str(view.summary))
        projectView = ProjectsView(self.root, self.connection, Mock(), Mock())
        self.assertEqual(view.orderChoice.cget("width"), projectView.orderChoice.cget("width"))
        self.assertEqual(view.orderChoice.pack_info()["padx"], projectView.orderChoice.pack_info()["padx"])
        self.assertEqual(materialRows(self.connection, self.projectId)[0].status, "Closed")
        self.assertEqual(view.table.set(str(first), "progress"), "100%")
        self.assertEqual(projectRows(self.connection)[0][4], 62.5)
        view.orderChoice.set("OrderByStatus")
        view.changeOrder()
        self.assertEqual(view.table.get_children()[:2], (str(second), str(first)))
        view.orderChoice.set("OrderByTime")
        view.changeOrder()
        self.assertEqual(view.table.get_children()[:2], (str(first), str(second)))
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)):
            view.startEdit(str(first), "progress")
            self.setEditorText(view, "10%")
            self.assertTrue(view.finishEdit())
        self.assertEqual(materialRows(self.connection, self.projectId)[0].status, "Open")
        self.assertEqual(projectRows(self.connection)[0][4], 40)

    def testMaterialOrderSelectionPreservesSavedModeOnFailure(self):
        closed = saveMaterial(self.connection, self.projectId, "Closed", progress=100)
        opened = saveMaterial(self.connection, self.projectId, "Open", progress=0)
        view = ProjectMaterialsView(self.root, self.connection, self.projectId, lambda: None)
        view.pack(fill="both", expand=True)
        self.root.deiconify()
        self.root.update()
        view.saveViewOrder = Mock(return_value=True)
        view.orderChoice.set("OrderByStatus")
        view.orderChoice.event_generate("<<ComboboxSelected>>")
        view.saveViewOrder.assert_called_once_with("ByStatus")
        self.assertEqual(view.appliedOrder, "ByStatus")
        self.assertEqual(view.table.get_children()[:2], (str(opened), str(closed)))
        view.saveViewOrder.return_value = False
        view.orderChoice.set("OrderByTime")
        view.orderChoice.event_generate("<<ComboboxSelected>>")
        self.assertEqual(view.orderChoice.get(), "OrderByStatus")
        self.assertEqual(view.appliedOrder, "ByStatus")
        self.assertEqual(view.table.get_children()[:2], (str(opened), str(closed)))

    def testProjectChartsFollowMaterialProgressAndTemporaryOrder(self):
        from Expenses import Application
        first = saveMaterial(self.connection, self.projectId, "FIRST", budget="25", progress=100)
        second = saveMaterial(self.connection, self.projectId, "SECOND", budget="75", progress=50)
        app = Application(self.root, self.connection)
        app.openProjectMaterial(self.projectId)
        self.root.update()
        view = app.projectMaterialTabs[self.projectId][1]
        chart = app.projectChartTabs[self.projectId][0]
        self.assertEqual(chart.projectMetrics[3], 75)
        self.assertEqual([row[0] for row in chart.materialRows], [])
        chart.showPhases.set(True)
        chart.refresh()
        self.assertEqual(
            [row[0] for row in chart.materialRows],
            ["FIRST", "SECOND"])
        chart.showPhases.set(False)
        chart.refresh()
        view.orderChoice.set("OrderByStatus")
        view.changeOrder()
        self.root.update()
        self.assertEqual([row[0] for row in chart.materialRows], [])
        self.assertEqual([row.identifier for row in materialRows(self.connection, self.projectId)],
                         [first, second])
        view.orderChoice.set("OrderByTime")
        view.changeOrder()
        self.root.update()
        self.assertEqual([row[0] for row in chart.materialRows], [])
        view.orderChoice.set("OrderByStatus")
        view.changeOrder()
        self.root.update()
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)):
            view.startEdit(str(second), "progress")
            self.setEditorText(view, "100")
            self.assertTrue(view.finishEdit())
        self.root.update()
        self.assertEqual(chart.projectMetrics[3], 100)
        app.tabs.select(app.projectsFrame)
        self.root.update()
        self.assertEqual(projectRows(self.connection)[0][3], "Closed")
        self.assertEqual(app.projectBudgets.table.set(str(self.projectId), "progress"), "100%")
        app.projectBudgets.startEdit(str(self.projectId), "progress")
        self.assertIsNone(app.projectBudgets.editor)

    def testProjectChartShowsOnlyMaterialsUntilPhasesOnlyIsEnabled(self):
        phase = saveMaterial(
            self.connection, self.projectId,
            "STRUCTURE", progress=30)
        saveMaterial(
            self.connection, self.projectId,
            "Mallazo", budget="100", progress=25)
        chart = ProjectDetailChartView(
            self.root, self.connection, self.projectId)
        chart.pack(fill="both", expand=True)
        self.root.geometry("800x500")
        self.root.deiconify()
        self.root.update()
        texts = [
            chart.canvas.itemcget(item, "text")
            for item in chart.canvas.find_all()
            if chart.canvas.type(item) == "text"]
        self.assertIn("Mallazo (M)", texts)
        self.assertNotIn("STRUCTURE", texts)
        chart.showPhases.set(True)
        chart.refresh()
        texts = [
            chart.canvas.itemcget(item, "text")
            for item in chart.canvas.find_all()
            if chart.canvas.type(item) == "text"]
        self.assertIn("STRUCTURE", texts)
        self.assertNotIn("Mallazo (M)", texts)

    def testTicketQuantityPrecedesSupplierForAllRows(self):
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [
            Item("Tile", "m2", 250, "3", supplier="Hardware")])
        emptyId = ensureTicket(self.connection, None)
        saveTicket(self.connection, emptyId, "Empty", "Other", "")
        view = TicketsView(self.root, self.connection, lambda: None)
        view.showAllMovementTickets()
        self.assertEqual(
            [view.table.column(f"#{index}", "id") for index in range(1, 5)],
            ["ticket", "product", "units", "supplier"])
        self.assertEqual((view.table.set("0", "units"), view.table.set("0", "supplier")),
                         ("3", "Hardware"))
        self.assertEqual((view.table.set(f"ticket:{emptyId}", "units"),
                          view.table.set(f"ticket:{emptyId}", "supplier")), ("", "Other"))
        view.draftItem.units = "2"
        view.draftItem.supplier = "Draft supplier"
        view.renderItems()
        self.assertEqual((view.table.set("__new", "units"),
                          view.table.set("__new", "supplier")), ("2", "Draft supplier"))

    def testTicketQuantityEditSavesBeforeMovingToSupplier(self):
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [
            Item("Tile", "m2", 250, "3", supplier="Hardware")])
        view = TicketsView(self.root, self.connection, lambda: None)
        view.selectTicketRecord(ticketId)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("0", "units")
            self.setEditorText(view, "4")
            view.moveTableEdit(view.finishItemEdit)
        self.assertEqual((view.editorItem, view.editorColumn), ("0", "supplier"))
        self.assertEqual(view.table.set("0", "units"), "4")
        self.assertEqual(view.table.set("0", "supplier"), "Hardware")
        self.assertEqual(loadTicketItems(self.connection, ticketId)[0].units, "4")
        view.cancelItemEdit()

    def testTicketItemBudgetWarningCanBeDeclinedOrAccepted(self):
        productId = saveProduct(self.connection, "Tile", "units", "12")
        saveMaterial(self.connection, self.projectId, "Tiles", productId=productId, budget="10")
        ticketId = ensureTicket(self.connection, None)
        view = TicketsView(self.root, self.connection, lambda: None)
        view.selectTicketRecord(ticketId)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("__new", "product")
        view.editor.set("Tile")
        with patch("showTickets.messagebox.askyesno", return_value=False) as confirm:
            self.assertFalse(view.finishItemEdit())
        self.assertEqual(loadTicketItems(self.connection, ticketId), [])
        self.assertIsNotNone(view.editor)
        self.assertEqual(confirm.call_args.kwargs["default"], "yes")
        self.assertEqual(confirm.call_args.kwargs["icon"], "warning")
        self.assertIn("Roof", confirm.call_args.args[1])
        self.assertIn("Tiles", confirm.call_args.args[1])
        with patch("showTickets.messagebox.askyesno", return_value=True) as confirm:
            self.assertTrue(view.finishItemEdit())
        confirm.assert_called_once()
        self.assertEqual(loadTicketItems(self.connection, ticketId)[0].totalCents(), 1200)

    def testTicketBudgetWarningOnIncreasingSavedItem(self):
        materialId = saveMaterial(self.connection, self.projectId, "Tiles", budget="10")
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [
            Item("Tile", unitPriceCents=500, projectId=self.projectId, materialId=materialId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        view.selectTicketRecord(ticketId)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)):
            view.startItemEdit("0", "units")
        self.setEditorText(view, "3")
        with patch("showTickets.messagebox.askyesno", return_value=False) as confirm:
            self.assertFalse(view.finishItemEdit())
        confirm.assert_called_once()
        self.assertEqual(loadTicketItems(self.connection, ticketId)[0].units, "1")

    def testMovementTicketBudgetWarningCancelsBeforeSaving(self):
        saveMaterial(self.connection, self.projectId, "Tiles", budget="10")
        movementId = self.connection.execute(
            "INSERT INTO movements (date, type, description, cents) "
            "VALUES ('2026-01-01', 'Gasto', 'Tile', 5000)").lastrowid
        view = MovementItemsView(self.root, self.connection, movementId, lambda: None)
        self.addCleanup(lambda: view.window.destroy() if view.window.winfo_exists() else None)
        view.items = [Item("Tile", unitPriceCents=1200, projectId=self.projectId)]
        with patch("showMovementItems.messagebox.askyesno", return_value=False) as confirm:
            view.save()
        confirm.assert_called_once()
        self.assertEqual(confirm.call_args.kwargs["default"], "yes")
        self.assertEqual(loadTicketItems(self.connection, view.ticket.identifier), [])
        with patch("showMovementItems.messagebox.askyesno", return_value=True):
            view.save()
        self.assertEqual(loadTicketItems(self.connection, view.ticket.identifier)[0].totalCents(), 1200)

    @unittest.skipUnless(os.name == "nt", "Windows desktop isolation")
    def testGuiUsesPrivateDesktop(self):
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.GetCurrentThreadId.restype = wintypes.DWORD
        user32.GetThreadDesktop.argtypes = [wintypes.DWORD]
        user32.GetThreadDesktop.restype = wintypes.HANDLE
        user32.OpenInputDesktop.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        user32.OpenInputDesktop.restype = wintypes.HANDLE
        user32.GetUserObjectInformationW.argtypes = [
            wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
        user32.GetUserObjectInformationW.restype = wintypes.BOOL
        user32.CloseDesktop.argtypes = [wintypes.HANDLE]
        user32.CloseDesktop.restype = wintypes.BOOL
        def desktopName(desktop):
            name = ctypes.create_unicode_buffer(256)
            if not user32.GetUserObjectInformationW(desktop, 2, name, ctypes.sizeof(name), None):
                raise ctypes.WinError(ctypes.get_last_error())
            return name.value
        privateDesktop = user32.GetThreadDesktop(kernel32.GetCurrentThreadId())
        inputDesktop = user32.OpenInputDesktop(0, False, 1)
        if not inputDesktop: raise ctypes.WinError(ctypes.get_last_error())
        try:
            self.assertTrue(desktopName(privateDesktop).startswith("ExpensesTest_"))
            self.assertNotEqual(desktopName(privateDesktop), desktopName(inputDesktop))
        finally:
            user32.CloseDesktop(inputDesktop)

    @unittest.skipUnless(os.name == "nt", "Windows desktop isolation")
    def testDesktopIsolationFailureDoesNotFallBackToUserDesktop(self):
        import ctypes
        import threading
        import isolateTestDesktop as desktopIsolation
        user32 = SimpleNamespace(
            CreateDesktopW=Mock(return_value=123),
            SetThreadDesktop=Mock(return_value=False),
            CloseDesktop=Mock(return_value=True))
        with patch.object(desktopIsolation, "testDesktop", threading.local()), patch.object(
                ctypes, "WinDLL", return_value=user32), patch.object(ctypes, "get_last_error", return_value=5):
            with self.assertRaises(OSError):
                desktopIsolation.isolateTestDesktop()
        user32.CloseDesktop.assert_called_once_with(123)

    def testProjectTabContextMenuClosesOnlyChosenProject(self):
        secondId = saveProject(self.connection, "Garden")
        tabs = ttk.Notebook(self.root)
        chartTabs = ttk.Notebook(self.root)
        marker = tk.PhotoImage(master=self.root, width=1, height=1)
        ticketsFrame = ttk.Frame(tabs)
        tabs.add(ticketsFrame, text="Tickets")
        app = SimpleNamespace(
            connection=self.connection, tabs=tabs, monthlyTabs=chartTabs,
            ticketsFrame=ticketsFrame, projectTabMarker=marker,
            projectMaterialTabs={}, projectChartTabs={}, refresh=Mock(), updateSummary=Mock(),
            openProjectTickets=Mock(), chartHeader=SimpleNamespace(schedule=Mock()))
        def openProjectChart(identifier, name, activate=False):
            chart = ttk.Frame(chartTabs)
            chart.refresh = Mock()
            chartTabs.add(chart, text=name)
            app.projectChartTabs[identifier] = (chart, chart)
        app.openProjectChart = openProjectChart
        app.saveOpenProjectTabs = lambda: NavigateApplicationMixin.saveOpenProjectTabs(app)
        app.closeProjectMaterial = lambda identifier: NavigateApplicationMixin.closeProjectMaterial(app, identifier)
        with patch("expenseApplication.navigateApplication.ttk", ttk, create=True):
            NavigateApplicationMixin.openProjectMaterial(app, self.projectId, activate=False)
            NavigateApplicationMixin.openProjectMaterial(app, secondId, activate=False)
        frame, view = app.projectMaterialTabs[self.projectId]
        buttons = [
            widget.cget("text") for child in view.winfo_children()
            for widget in child.winfo_children() if isinstance(widget, ttk.Button)]
        self.assertNotIn("Close", buttons)
        index = list(tabs.tabs()).index(str(frame))
        menu = Mock()
        with patch("expenseApplication.navigateApplication.tk", tk, create=True), patch.object(
                tabs, "index", return_value=index), patch.object(tk, "Menu", return_value=menu):
            self.assertEqual(NavigateApplicationMixin.openTabMenu(
                app, Mock(x=10, y=2, x_root=20, y_root=10)), "break")
        close = next(call.kwargs["command"] for call in menu.add_command.call_args_list
                     if call.kwargs["label"] == "Close project tab")
        close()
        self.assertNotIn(self.projectId, app.projectMaterialTabs)
        self.assertNotIn(self.projectId, app.projectChartTabs)
        self.assertIn(secondId, app.projectMaterialTabs)
        self.assertEqual(
            self.connection.execute(
                "SELECT value FROM app_settings WHERE key = 'open_project_tabs'").fetchone(),
            (str(secondId),))
        self.assertEqual(
            self.connection.execute("SELECT COUNT(*) FROM projects").fetchone(), (2,))

    def testProjectTabRenamePersistsAndSynchronizesBothTabs(self):
        from Expenses import Application
        app = Application(self.root, self.connection)
        app.openProjectMaterial(self.projectId)
        with patch(
                "expenseApplication.navigateApplication.simpledialog.askstring",
                return_value="  Custom Roof  "):
            NavigateApplicationMixin.changeProjectTabName(
                app, self.projectId)
        materialFrame = app.projectMaterialTabs[self.projectId][0]
        chart = app.projectChartTabs[self.projectId][0]
        self.assertEqual(
            app.tabs.tab(materialFrame, "text"), "Custom Roof")
        self.assertEqual(
            app.monthlyTabs.tab(chart, "text"), "Custom Roof")
        self.assertEqual(
            self.connection.execute(
                "SELECT value FROM app_settings WHERE key = ?",
                (f"project_tab_name_{self.projectId}",)).fetchone(),
            ("Custom Roof",))
        self.assertEqual(
            self.connection.execute(
                "SELECT name FROM projects WHERE id = ?",
                (self.projectId,)).fetchone(),
            ("Custom Roof",))
        app.refresh()
        self.assertEqual(
            app.tabs.tab(materialFrame, "text"), "Custom Roof")
        self.assertEqual(
            app.monthlyTabs.tab(chart, "text"), "Custom Roof")
        self.assertEqual(
            app.projectBudgets.table.set(
                str(self.projectId), "project"),
            "Custom Roof")
        with patch(
                "expenseApplication.navigateApplication.simpledialog.askstring",
                return_value="  Obras  "):
            NavigateApplicationMixin.changeProjectsTabName(app)
        self.assertEqual(
            app.tabs.tab(app.projectsFrame, "text"), "Obras")
        self.assertEqual(
            app.monthlyTabs.tab(app.projectChart, "text"), "Obras")
        self.assertEqual(
            self.connection.execute(
                "SELECT value FROM app_settings "
                "WHERE key = 'projects_tab_name'").fetchone(),
            ("Obras",))

    def testTableTabColorsPersistForEveryLowerTab(self):
        from Expenses import Application
        app = Application(self.root, self.connection)
        with patch(
                "Expenses.colorchooser.askcolor",
                return_value=((18, 52, 86), "#123456")):
            app.editTableTabColor(str(app.productsFrame))
        self.assertEqual(
            self.connection.execute(
                "SELECT value FROM app_settings "
                "WHERE key = 'table_tab_color_products'").fetchone(),
            ("#123456",))
        image = app.tabs.tab(app.productsFrame, "image")
        self.assertTrue(image)
        reopened = Application(self.root, self.connection)
        self.assertTrue(reopened.tabs.tab(
            reopened.productsFrame, "image"))
        self.assertEqual(
            reopened.tableTabColor(
                str(reopened.productsFrame)), "#123456")
        styleName = reopened.productsView.table.cget("style")
        style = ttk.Style(reopened.window)
        self.assertEqual(
            style.lookup(styleName, "fieldbackground"), "#123456")
        self.assertEqual(
            reopened.monthlyTabs.tab(
                reopened.catalogCharts["Products"], "image"),
            reopened.tabs.tab(
                reopened.productsFrame, "image"))

    def testFixedTableColorsSurviveRefreshLikeProjectMaterials(self):
        from Expenses import Application
        saveProject(self.connection, "Garden")
        saveSupplier(self.connection, "Shop")
        saveSupplier(self.connection, "Depot")
        saveProduct(self.connection, "Tile", "units", "2", "Shop")
        saveProduct(self.connection, "Brick", "units", "3", "Depot")
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [
            Item("Tile", unitPriceCents=200, supplier="Shop"),
            Item("Brick", unitPriceCents=300, supplier="Depot")])
        app = Application(self.root, self.connection)
        app.openProjectMaterial(self.projectId)
        for frame, view, chart in (
                (app.projectsFrame, app.projectBudgets, app.projectChart),
                (app.ticketsFrame, app.ticketsView, app.catalogCharts["Tickets"]),
                (app.productsFrame, app.productsView, app.catalogCharts["Products"]),
                (app.suppliersFrame, app.suppliersView, app.catalogCharts["Suppliers"])):
            with self.subTest(tab=app.tableTabKey(str(frame))):
                view.refresh()
                with patch.object(app.monthlyTabs, "index", return_value=app.monthlyTabs.index(chart)), patch("Expenses.tk.Menu") as createMenu:
                    self.assertEqual(app.openChartTabMenu(SimpleNamespace(x=0, y=0, x_root=0, y_root=0)), "break")
                    editColor = createMenu.return_value.add_command.call_args_list[0].kwargs
                    self.assertEqual(editColor["label"], "Edit color...")
                    with patch("Expenses.colorchooser.askcolor", return_value=((18, 52, 86), "#123456")):
                        editColor["command"]()
                for refresh in (False, True):
                    if refresh: view.refresh()
                    rows = [item for item in view.table.get_children() if item != "__new"]
                    self.assertGreaterEqual(len(rows), 2)
                    for item in rows:
                        backgrounds = [
                            str(view.table.tag_configure(tag, "background"))
                            for tag in view.table.item(item, "tags")
                            if not tag.startswith("__stripe")]
                        self.assertTrue(all(color in ("", "#123456") for color in backgrounds))
                    stripes = [
                        str(view.table.tag_configure(tag, "background"))
                        for tag in view.table.item(rows[1], "tags")
                        if tag.startswith("__stripe")]
                    self.assertEqual(stripes, ["#113151"])
                    self.assertEqual(str(view.table.tag_configure("__new_row", "background")), "#eef6ee")
                    self.assertEqual(
                        app.tabs.tab(frame, "image"),
                        app.monthlyTabs.tab(chart, "image"))

    def testProjectTabsDragSynchronizesBothRowsAndPersists(self):
        from Expenses import Application
        from projectTickets.reorderProjectTabs import projectTabIds
        second = saveProject(self.connection, "Garden")
        third = saveProject(self.connection, "Kitchen")
        window = tk.Toplevel(self.root)
        window.geometry("1500x800+0+0")
        app = Application(window, self.connection)
        for identifier in (self.projectId, second, third):
            app.openProjectMaterial(identifier, activate=False)
        window.update()

        def drag(notebook, source, target):
            entries = app.projectMaterialTabs if notebook is app.tabs else app.projectChartTabs
            sourceIndex = notebook.index(entries[source][0])
            targetIndex = notebook.index(entries[target][0])
            positions = {sourceIndex: [], targetIndex: []}
            for x in range(notebook.winfo_width()):
                try: index = notebook.index(f"@{x},8")
                except tk.TclError: continue
                if index in positions: positions[index].append(x)
            self.assertTrue(all(positions.values()))
            start = positions[sourceIndex][len(positions[sourceIndex]) // 2]
            end = positions[targetIndex][len(positions[targetIndex]) // 2]
            notebook.event_generate("<ButtonPress-1>", x=start, y=8)
            notebook.event_generate("<B1-Motion>", x=end, y=8)
            notebook.event_generate("<ButtonRelease-1>", x=end, y=8)
            window.update()

        drag(app.tabs, self.projectId, third)
        expected = [second, third, self.projectId]
        self.assertEqual(projectTabIds(app, app.tabs), expected)
        self.assertEqual(projectTabIds(app, app.monthlyTabs), expected)
        self.assertEqual(self.connection.execute(
            "SELECT value FROM app_settings WHERE key = 'open_project_tabs'").fetchone()[0],
            ",".join(map(str, expected)))
        with patch.object(app, "saveOpenProjectTabs", side_effect=sqlite3.OperationalError("locked")), patch(
                "projectTickets.reorderProjectTabs.messagebox.showerror") as error:
            drag(app.tabs, self.projectId, second)
        error.assert_called_once()
        self.assertEqual(projectTabIds(app, app.tabs), expected)
        self.assertEqual(projectTabIds(app, app.monthlyTabs), expected)
        drag(app.monthlyTabs, self.projectId, second)
        expected = [self.projectId, second, third]
        self.assertEqual(projectTabIds(app, app.tabs), expected)
        self.assertEqual(projectTabIds(app, app.monthlyTabs), expected)
        drag(app.monthlyTabs, third, self.projectId)
        expected = [third, self.projectId, second]
        window.destroy()
        window = tk.Toplevel(self.root)
        self.addCleanup(window.destroy)
        restored = Application(window, self.connection)
        window.update()
        self.assertEqual(projectTabIds(restored, restored.tabs), expected)
        self.assertEqual(projectTabIds(restored, restored.monthlyTabs), expected)

    def testProjectAndMaterialBarClicksNavigateToTickets(self):
        from Expenses import Application
        first = saveMaterial(self.connection, self.projectId, "Tiles", budget="100")
        second = saveMaterial(self.connection, self.projectId, "Glue", budget="100")
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [
            Item("Tile", unitPriceCents=100, projectId=self.projectId, materialId=first, ticketId=ticketId),
            Item("Glue", unitPriceCents=100, projectId=self.projectId, materialId=second, ticketId=ticketId)])
        window = tk.Toplevel(self.root)
        self.addCleanup(window.destroy)
        window.geometry("1400x800+0+0")
        app = Application(window, self.connection)
        app.monthlyTabs.select(app.projectChart)
        window.update()

        def clickBar(canvas, item, count=1):
            left, top, right, bottom = canvas.coords(item)
            x = int((left + right) / 2 - canvas.canvasx(0))
            y = int(top + (bottom - top) / 4)
            canvas.event_generate("<Motion>", x=x, y=y)
            for index in range(count):
                timestamp = 2000 + index * 30
                canvas.event_generate("<ButtonPress-1>", x=x, y=y, time=timestamp)
                canvas.event_generate("<ButtonRelease-1>", x=x, y=y, time=timestamp + 10)
            window.update()

        clickBar(app.projectChart.canvas, app.projectChart.canvas.find_withtag("stackedBudget")[0])
        window.after(550, window.quit)
        window.mainloop()
        window.update()
        self.assertIn(self.projectId, app.projectMaterialTabs)
        self.assertEqual(app.tabs.select(), str(app.projectMaterialTabs[self.projectId][0]))
        detail = app.projectChartTabs[self.projectId][0]
        self.assertEqual(app.monthlyTabs.select(), str(detail))
        item = next(item for item in detail.canvas.find_withtag("stackedBudget")
                    if f"materialItem{second}" in detail.canvas.gettags(item))
        clickBar(detail.canvas, item, 2)
        window.after(550, window.quit)
        window.mainloop()
        window.update()
        self.assertEqual(app.tabs.select(), str(app.ticketsFrame))
        self.assertEqual((app.ticketsView.ticketProjectId, app.ticketsView.ticketMaterialId),
                         (self.projectId, second))
        self.assertEqual([item.concept for item in app.ticketsView.items], ["Glue"])

    def testProjectChartDoubleClickOpensTicketsWithoutOpeningProject(self):
        from Expenses import Application
        material = saveMaterial(self.connection, self.projectId, "Tiles", budget="100")
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [
            Item("Tile", unitPriceCents=100, projectId=self.projectId, materialId=material)])
        window = tk.Toplevel(self.root)
        self.addCleanup(window.destroy)
        window.geometry("1400x800+0+0")
        app = Application(window, self.connection)
        app.monthlyTabs.select(app.projectChart)
        window.update()
        canvas = app.projectChart.canvas
        bar = canvas.find_withtag("stackedBudget")[0]
        left, top, right, bottom = canvas.coords(bar)
        x, y = int((left + right) / 2), int(top + (bottom - top) / 3)
        canvas.event_generate("<Motion>", x=x, y=y)
        for timestamp in (1000, 1030):
            canvas.event_generate("<ButtonPress-1>", x=x, y=y, time=timestamp)
            canvas.event_generate("<ButtonRelease-1>", x=x, y=y, time=timestamp + 10)
        window.update()
        self.assertEqual(app.tabs.select(), str(app.ticketsFrame))
        self.assertEqual([item.concept for item in app.ticketsView.items], ["Tile"])
        window.after(550, window.quit)
        window.mainloop()
        self.assertNotIn(self.projectId, getattr(app, "projectMaterialTabs", {}))
        self.assertEqual(app.tabs.select(), str(app.ticketsFrame))

    def testGroupedProjectAndMaterialBarsOpenCombinedItems(self):
        from Expenses import Application
        first = saveMaterial(self.connection, self.projectId, "Large", budget="1000")
        second = saveMaterial(self.connection, self.projectId, "Small A", budget="1")
        third = saveMaterial(self.connection, self.projectId, "Small B", budget="1")
        otherProject = saveProject(self.connection, "Other")
        otherMaterial = saveMaterial(self.connection, otherProject, "Small", budget="1")
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [
            Item("Large", unitPriceCents=100, projectId=self.projectId, materialId=first),
            Item("A", unitPriceCents=100, projectId=self.projectId, materialId=second),
            Item("B", unitPriceCents=100, projectId=self.projectId, materialId=third),
            Item("Other", unitPriceCents=100, projectId=otherProject, materialId=otherMaterial)])
        window = tk.Toplevel(self.root)
        self.addCleanup(window.destroy)
        window.geometry("1400x800+0+0")
        app = Application(window, self.connection)

        def doubleClick(canvas, tag):
            window.update()
            bar = next(item for item in canvas.find_withtag(tag)
                       if "stackedBudget" in canvas.gettags(item))
            left, top, right, bottom = canvas.coords(bar)
            x, y = int((left + right) / 2), int(top + (bottom - top) / 2)
            canvas.event_generate("<Motion>", x=x, y=y)
            for timestamp in (1000, 1030):
                canvas.event_generate("<ButtonPress-1>", x=x, y=y, time=timestamp)
                canvas.event_generate("<ButtonRelease-1>", x=x, y=y, time=timestamp + 10)
            window.update()

        app.monthlyTabs.select(app.projectChart)
        doubleClick(app.projectChart.canvas, "projectGrouped")
        self.assertEqual([item.concept for item in app.ticketsView.items], ["Other"])
        app.openProjectMaterial(self.projectId)
        window.update()
        detail = app.projectChartTabs[self.projectId][0]
        doubleClick(detail.canvas, "materialGrouped")
        self.assertCountEqual([item.concept for item in app.ticketsView.items], ["A", "B"])

    def testProjectTabOrderDoesNotConsumeUndoOrRevert(self):
        from Expenses import Application
        from projectTickets.reorderProjectTabs import projectTabIds, reorderProjectTabs
        from saveMovement import saveMovement
        second = saveProject(self.connection, "Garden")
        window = tk.Toplevel(self.root)
        self.addCleanup(window.destroy)
        app = Application(window, self.connection)
        app.openProjectMaterial(self.projectId, activate=False)
        app.openProjectMaterial(second, activate=False)
        saveMovement(self.connection, "2024-01-01", "Gasto", "Coffee", "1")
        app.refresh()
        count = len(app.editUndoSnapshots)
        reorderProjectTabs(app, [second, self.projectId])
        app.saveOpenProjectTabs()
        app.refresh()
        self.assertEqual(len(app.editUndoSnapshots), count)
        self.assertTrue(app.undoEdit())
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM movements").fetchone()[0], 0)
        self.assertEqual(projectTabIds(app, app.tabs), [second, self.projectId])
        self.assertEqual(self.connection.execute(
            "SELECT value FROM app_settings WHERE key = 'open_project_tabs'").fetchone()[0],
            f"{second},{self.projectId}")

    def testNewMaterialDefaultsRemainEditable(self):
        view = ProjectMaterialsView(
            self.root, self.connection, self.projectId, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)):
            view.startEdit("__new", "material")
            self.setEditorText(view, "Tiles")
            self.assertTrue(view.finishEdit())
            identifier = str(materialRows(self.connection, self.projectId)[0].identifier)
            self.assertEqual(
                (view.table.set(identifier, "quantity"), view.table.set(identifier, "units")),
                ("1", "units"))
            for column, value in (("quantity", "2.5"), ("units", "m2")):
                view.startEdit(identifier, column)
                self.setEditorText(view, value)
                self.assertTrue(view.finishEdit())
            view.refresh()
            self.assertEqual(
                (view.table.set(identifier, "quantity"), view.table.set(identifier, "units")),
                ("2.5", "m2"))
            view.startEdit(identifier, "quantity")
            self.setEditorText(view, "")
            self.assertTrue(view.finishEdit())
            self.assertEqual(materialRows(self.connection, self.projectId)[0].totalUnits, "")

    def testMaterialComboboxLinksProductAndDerivesBudget(self):
        productId = saveProduct(
            self.connection, "Ceramic tile", "m2",
            "12,50", "Builder")
        view = ProjectMaterialsView(
            self.root, self.connection, self.projectId,
            lambda: None)
        with patch.object(
                view.table, "bbox",
                return_value=(0, 0, 180, 22)):
            view.startEdit("__new", "material")
            self.assertIsInstance(view.editor, ttk.Combobox)
            self.setEditorText(view, "Ceramic tile")
            self.assertTrue(view.finishEdit())
        material = materialRows(self.connection, self.projectId)[0]
        self.assertEqual(material.productId, productId)
        self.assertEqual(material.budgetCents, 1250)
        self.assertEqual(material.magnitude, "m2")
        self.assertEqual(
            view.table.set(str(material.identifier), "unitPrice"),
            "12,50 €")
        self.assertFalse(
            view.isEditableCell(
                str(material.identifier), "budget"))
        with patch.object(
                view.table, "bbox",
                return_value=(0, 0, 180, 22)):
            view.startEdit(str(material.identifier), "quantity")
            self.setEditorText(view, "3")
            self.assertTrue(view.finishEdit())
        self.assertEqual(
            materialRows(
                self.connection, self.projectId)[0].budgetCents,
            3750)
        with patch.object(
                view.table, "bbox",
                return_value=(0, 0, 180, 22)):
            view.startEdit(str(material.identifier), "material")
            self.setEditorText(view, "Custom labor")
            self.assertTrue(view.finishEdit())
        manual = materialRows(self.connection, self.projectId)[0]
        self.assertIsNone(manual.productId)
        self.assertTrue(
            view.isEditableCell(
                str(manual.identifier), "budget"))
        with patch.object(
                view.table, "bbox",
                return_value=(0, 0, 180, 22)):
            view.startEdit(str(manual.identifier), "budget")
            self.setEditorText(view, "30")
            self.assertTrue(view.finishEdit())
        self.assertEqual(
            view.table.set(
                str(manual.identifier), "unitPrice"),
            "10,00 €")

    def testPhaseQuantityEditsDays(self):
        identifier = saveMaterial(
            self.connection, self.projectId,
            "STRUCTURE", days=5)
        view = ProjectMaterialsView(
            self.root, self.connection, self.projectId,
            lambda: None)
        self.assertEqual(
            view.table.set(str(identifier), "quantity"), "5")
        self.assertEqual(
            view.table.set(str(identifier), "units"), "days")
        self.assertFalse(
            view.isEditableCell(str(identifier), "budget"))
        self.assertFalse(
            view.isEditableCell(str(identifier), "units"))
        self.assertTrue(
            view.isEditableCell(str(identifier), "progress"))
        self.assertTrue(
            view.isEditableCell(str(identifier), "quantity"))
        with patch.object(
                view.table, "bbox",
                return_value=(0, 0, 180, 22)):
            view.startEdit(str(identifier), "quantity")
            self.setEditorText(view, "7")
            self.assertTrue(view.finishEdit())
        phase = materialRows(
            self.connection, self.projectId)[0]
        self.assertEqual((phase.days, phase.totalUnits), (7, ""))

    def testMaterialNamesShowCatalogAndManualKindsWithoutSavingSuffix(self):
        productId = saveProduct(
            self.connection, "Tile", "m2",
            "10", "Supplier")
        product = saveMaterial(
            self.connection, self.projectId,
            "Tile", productId=productId, totalUnits="2")
        manual = saveMaterial(
            self.connection, self.projectId,
            "Labor", budget="50")
        phase = saveMaterial(
            self.connection, self.projectId,
            "FINISHING")
        view = ProjectMaterialsView(
            self.root, self.connection, self.projectId,
            lambda: None)
        self.assertEqual(
            view.table.set(str(product), "material"), "Tile")
        self.assertEqual(
            view.table.set(str(manual), "material"), "Labor")
        self.assertEqual(
            view.table.set(str(phase), "material"), "FINISHING")
        self.assertEqual(
            [row[0] for row in loadProjectDetailChart(
                self.connection, self.projectId)[1]],
            ["Tile (P)", "Labor (M)", "FINISHING"])
        with patch.object(
                view.table, "bbox",
                return_value=(0, 0, 180, 22)):
            view.startEdit(str(manual), "budget")
            self.setEditorText(view, "60")
            self.assertTrue(view.finishEdit())
        material = next(
            row for row in materialRows(
                self.connection, self.projectId)
            if row.identifier == manual)
        self.assertEqual((material.name, material.budgetCents),
                         ("Labor", 6000))

    def testMaterialProductListShowsTicketProductDetails(self):
        saveProduct(
            self.connection, "Ceramic tile", "m2",
            "12,50", "Builder")
        view = ProjectMaterialsView(
            self.root, self.connection, self.projectId,
            lambda: None)
        with patch.object(
                view.table, "bbox",
                return_value=(0, 0, 180, 22)):
            view.startEdit("__new", "material")
        choice = "Ceramic tile | 12,50 € | Builder | m2"
        self.assertIn(choice, view.editor.cget("values"))
        self.setEditorText(view, choice)
        self.assertTrue(view.finishEdit())
        material = materialRows(
            self.connection, self.projectId)[0]
        self.assertEqual(material.name, "Ceramic tile")
        self.assertEqual(material.unitPriceCents, 1250)
        self.assertEqual(material.supplier, "Builder")
        self.assertEqual(material.magnitude, "m2")

    def testMaterialKeyboardNavigationSkipsLessUsedColumns(self):
        first = saveMaterial(self.connection, self.projectId, "First")
        second = saveMaterial(self.connection, self.projectId, "Second")
        view = ProjectMaterialsView(self.root, self.connection, self.projectId, lambda: None)
        view.pack(fill="both", expand=True)
        self.root.geometry("1200x300")
        self.root.deiconify()
        self.root.update()
        view.startEdit(str(first), "material")
        for key, expected in (("<Return>", (str(second), "material")),
                              ("<Tab>", (str(second), "budget")),
                              ("<Return>", ("__new", "material")),
                              ("<Tab>", ("__new", "material"))):
            view.editor.focus_force()
            self.root.update()
            view.editor.event_generate(key)
            self.root.update()
            self.assertEqual((view.editorItem, view.editorColumn), expected)
        view.cancelEdit()
        view.startEdit("__new", "material")
        self.setEditorText(view, "Third")
        view.moveTableEdit(view.finishEdit)
        third = str(materialRows(self.connection, self.projectId)[-1].identifier)
        self.assertEqual((view.editorItem, view.editorColumn), (third, "budget"))
        view.cancelEdit()
        for column, value in (("quantity", "2"), ("units", "m2"), ("progress", "25")):
            view.startEdit(str(first), column)
            self.setEditorText(view, value)
            view.moveTableEdit(view.finishEdit)
            self.assertEqual((view.editorItem, view.editorColumn), (str(second), "material"))
            view.cancelEdit()
        material = materialRows(self.connection, self.projectId)[0]
        self.assertEqual((material.totalUnits, material.magnitude, material.progress), ("2", "m2", 25))
        view.table["displaycolumns"] = ("material", "quantity", "units", "budget", "progress")
        view.startEdit(str(first), "quantity")
        view.moveTableEdit(view.finishEdit)
        self.assertEqual((view.editorItem, view.editorColumn), (str(first), "budget"))
        view.cancelEdit()

    def testAutomaticVariousDefaultsAppearAndRemainEditable(self):
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [Item("Loose", projectId=self.projectId)])
        materialId = str(materialRows(self.connection, self.projectId)[0].identifier)
        view = ProjectMaterialsView(self.root, self.connection, self.projectId, lambda: None)
        self.assertEqual((view.table.set(materialId, "quantity"), view.table.set(materialId, "units")), ("1", "units"))
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)):
            for column, value in (("quantity", "3"), ("units", "m2")):
                view.startEdit(materialId, column)
                self.setEditorText(view, value)
                self.assertTrue(view.finishEdit())
        material = materialRows(self.connection, self.projectId)[0]
        self.assertEqual((material.totalUnits, material.magnitude), ("3", "m2"))

    def testNewProjectButtonStaysInProjectsTable(self):
        onOpen = Mock()
        view = ProjectsView(self.root, self.connection, lambda: None, onOpen)
        with patch("tkinter.simpledialog.askstring", return_value="Garden"):
            view.createNewProject()
        self.root.update_idletasks()
        identifier = self.connection.execute(
            "SELECT id FROM projects WHERE name = 'Garden'").fetchone()[0]
        onOpen.assert_not_called()
        self.assertIn(str(identifier), view.table.get_children())
        self.assertIn("__new", view.table.get_children())

    def testNewMaterialButtonCreatesMaterialWithDefaults(self):
        onChange = Mock()
        view = ProjectMaterialsView(self.root, self.connection, self.projectId, onChange)
        controls = view.orderChoice.master
        buttons = [widget for widget in controls.winfo_children() if isinstance(widget, ttk.Button)]
        self.assertEqual([button.cget("text") for button in buttons], ["New material...", "Delete materials"])
        with patch("showProjectMaterials.simpledialog.askstring", return_value="  Tiles  "):
            buttons[0].invoke()
        self.root.update_idletasks()
        material = materialRows(self.connection, self.projectId)[0]
        self.assertEqual((material.name, material.totalUnits, material.magnitude), ("Tiles", "1", "units"))
        self.assertEqual(view.table.selection(), (str(material.identifier),))
        self.assertIn("__new", view.table.get_children())
        self.assertEqual(self.connection.execute(
            "SELECT budgetCreated FROM projects WHERE id = ?", (self.projectId,)).fetchone(), (1,))
        onChange.assert_called_once()

    def testNewMaterialCancelledOrInvalidDoesNotCreateRecord(self):
        view = ProjectMaterialsView(self.root, self.connection, self.projectId, lambda: None)
        for value in (None, "", "   "):
            with patch("showProjectMaterials.simpledialog.askstring", return_value=value):
                view.createNewMaterial()
        self.assertEqual(materialRows(self.connection, self.projectId), [])
        with patch("showProjectMaterials.simpledialog.askstring", return_value="Tiles"), patch(
                "showProjectMaterials.saveMaterial", side_effect=ValueError("Write failed")), patch(
                "showProjectMaterials.messagebox.showerror") as error:
            view.createNewMaterial()
        error.assert_called_once()
        self.assertEqual(materialRows(self.connection, self.projectId), [])

    def testNewProjectReturnMovesToEditableDays(self):
        onOpen = Mock()
        view = ProjectsView(self.root, self.connection, lambda: None, onOpen)
        view.pack(fill="both", expand=True)
        self.root.deiconify()
        self.root.update()
        self.root.focus_force()
        view.startEdit("__new", "project")
        self.setEditorText(view, "Garden")
        view.editor.focus_force()
        self.root.update()
        view.editor.event_generate("<Return>")
        self.root.update()
        identifier = self.connection.execute(
            "SELECT id FROM projects WHERE name = 'Garden'").fetchone()[0]
        onOpen.assert_not_called()
        self.assertEqual((view.editorItem, view.editorColumn), (str(identifier), "days"))
        view.cancelEdit()
        view.startEdit(str(identifier), "estimated")
        self.assertIsNone(view.editor)
        self.assertEqual(self.connection.execute(
            "SELECT estimatedCents FROM projects WHERE id = ?",
            (identifier,)).fetchone(), (0,))
        self.assertIsNone(view.editor)
        onOpen.assert_not_called()

    def testEnterNavigatesVisibleEditableColumnsAndRows(self):
        projects = ProjectsView(self.root, self.connection, lambda: None, Mock())
        second = saveProject(self.connection, "Workshop")
        projects.refresh()
        with patch.object(projects.table, "bbox", return_value=(0, 0, 180, 22)):
            projects.startEdit(str(self.projectId), "project")
            projects.moveTableEdit(projects.finishEdit)
            self.assertEqual((projects.editorItem, projects.editorColumn), (str(self.projectId), "days"))
            projects.moveTableEdit(projects.finishEdit)
            self.assertEqual((projects.editorItem, projects.editorColumn), (str(second), "project"))
            projects.cancelEdit()

        productId = saveProduct(self.connection, "Tile", "m2", "10")
        products = ProductsView(self.root, self.connection, lambda: None)
        products.table["displaycolumns"] = ("concept", "unitPrice", "supplier")
        with patch.object(products.table, "bbox", return_value=(0, 0, 180, 22)):
            products.startEdit(str(productId), "concept")
            products.moveTableEdit(products.finishEdit)
            self.assertEqual((products.editorItem, products.editorColumn), (str(productId), "unitPrice"))
            self.setEditorText(products, "invalid")
            with patch("showProducts.messagebox.showerror") as error:
                products.moveTableEdit(products.finishEdit)
            error.assert_called_once()
            self.assertEqual((products.editorItem, products.editorColumn), (str(productId), "unitPrice"))
            products.cancelEdit()

    def testTabOpensNextEditableCellAndNextRow(self):
        second = saveProject(self.connection, "Workshop")
        view = ProjectsView(self.root, self.connection, lambda: None, Mock())
        view.pack(fill="both", expand=True)
        self.root.geometry("1200x300")
        self.root.deiconify()
        self.root.update()
        view.startEdit(str(self.projectId), "project")
        view.editor.focus_force()
        self.root.update()
        view.editor.event_generate("<Tab>")
        self.root.update()
        self.assertEqual((view.editorItem, view.editorColumn), (str(self.projectId), "days"))
        view.editor.focus_force()
        self.root.update()
        view.editor.event_generate("<Tab>")
        self.root.update()
        self.assertEqual((view.editorItem, view.editorColumn), (str(second), "project"))
        self.assertIsNotNone(view.editor)
        view.cancelEdit()

    def testTabOnTicketPopupSelectsAndAdvances(self):
        ticketId = ensureTicket(self.connection, None)
        productId = saveProduct(self.connection, "Tile", "m2", "10")
        view = TicketsView(self.root, self.connection, lambda: None)
        view.pack(fill="both", expand=True)
        self.root.deiconify()
        self.root.update()
        view.startItemEdit("__new", "product")
        self.root.update()
        editor = view.editor
        popup = editor.tk.call("ttk::combobox::PopdownWindow", editor)
        listbox = f"{popup}.f.l"
        editor.tk.call(listbox, "selection", "clear", 0, "end")
        editor.tk.call(listbox, "selection", "set", 0)
        editor.tk.call("focus", "-force", listbox)
        editor.tk.call("event", "generate", listbox, "<Tab>")
        self.root.update()
        self.assertEqual((view.editorItem, view.editorColumn), ("0", "units"))
        self.assertEqual(view.items[0].productId, productId)
        self.assertEqual(view.items[0].ticketId, ticketId)
        view.cancelItemEdit()

    def testTabKeepsInvalidEditAndReusesEmptyDraft(self):
        productId = saveProduct(self.connection, "Tile", "m2", "10")
        view = ProductsView(self.root, self.connection, lambda: None)
        view.pack(fill="both", expand=True)
        self.root.deiconify()
        self.root.update()
        view.startEdit(str(productId), "unitPrice")
        self.setEditorText(view, "invalid")
        view.editor.focus_force()
        self.root.update()
        with patch("showProducts.messagebox.showerror") as error:
            view.editor.event_generate("<Tab>")
            self.root.update()
        error.assert_called_once()
        self.assertEqual((view.editorItem, view.editorColumn), (str(productId), "unitPrice"))
        self.assertEqual(view.editor.get(), "invalid")
        view.cancelEdit()

        suppliers = SuppliersView(self.root, self.connection, lambda: None)
        with patch.object(suppliers.table, "bbox", return_value=(0, 0, 180, 22)):
            suppliers.startEdit("__new")
            suppliers.moveTableEdit(suppliers.finishEdit)
        self.assertEqual((suppliers.editorItem, suppliers.editorColumn), ("__new", "supplier"))
        suppliers.cancelEdit()

    def testMovingToVisibleCellDoesNotFlushIdleCallbacks(self):
        onChange = Mock()
        view = ProjectsView(self.root, self.connection, onChange, Mock())
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch.object(
                view.table, "update_idletasks") as update:
            view.startEdit(str(self.projectId), "project")
            self.setEditorText(view, "Updated")
            view.moveTableEdit(view.finishEdit)
        self.assertEqual((view.editorItem, view.editorColumn), (str(self.projectId), "days"))
        update.assert_not_called()
        onChange.assert_not_called()
        view.cancelEdit()

    def testUnchangedCatalogCellsDoNotWriteOrRebuild(self):
        materialId = saveMaterial(self.connection, self.projectId, "Tiles")
        productId = saveProduct(self.connection, "Tile", "m2", "10")
        supplierId = saveSupplier(self.connection, "Builder")
        views = (
            (ProjectsView(self.root, self.connection, Mock(), Mock()), self.projectId, "project", "showProjects.saveProject"),
            (ProjectMaterialsView(self.root, self.connection, self.projectId, Mock()), materialId, "material", "showProjectMaterials.saveMaterial"),
            (ProductsView(self.root, self.connection, Mock()), productId, "concept", "showProducts.saveProduct"),
            (SuppliersView(self.root, self.connection, Mock()), supplierId, "supplier", "showSuppliers.saveSupplier"))
        for view, identifier, column, save in views:
            with self.subTest(view=type(view).__name__), patch.object(
                    view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                    save) as write, patch.object(view, "refresh") as refresh:
                if isinstance(view, SuppliersView): view.startEdit(str(identifier))
                else: view.startEdit(str(identifier), column)
                self.assertTrue(view.finishEdit())
                self.assertIsNone(view.editor)
                self.assertEqual(view.lastTableEditItem, str(identifier))
                write.assert_not_called()
                refresh.assert_not_called()
                view.onChange.assert_not_called()

    def testChangedProjectUpdatesInPlaceWithOrderAndFilter(self):
        second = saveProject(self.connection, "Workshop")
        view = ProjectsView(self.root, self.connection, Mock(), Mock())
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch.object(
                view, "refresh") as refresh:
            view.startEdit(str(self.projectId), "project")
            self.setEditorText(view, "  Zebra  roof  ")
            self.assertTrue(view.finishEdit())
            self.assertEqual(view.table.set(str(self.projectId), "project"), "Zebra roof")
            self.assertEqual(view.table.get_children()[:2], (str(self.projectId), str(second)))
            view.startEdit(str(self.projectId), "days")
            self.setEditorText(view, "12")
            self.assertTrue(view.finishEdit())
            self.assertEqual(view.table.set(str(self.projectId), "days"), "12")
            refresh.assert_not_called()
        view.tableFilter.text.set("workshop")
        self.assertEqual(view.table.get_children(), (str(second), "__new"))
        view.tableFilter.text.set("")
        self.assertEqual(view.table.get_children()[:2], (str(self.projectId), str(second)))

    def testChangedProjectRespectsActiveFilterAndSort(self):
        second = saveProject(self.connection, "Workshop", days=5)
        view = ProjectsView(self.root, self.connection, Mock(), Mock())
        view.tableFilter.sort("days")
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)):
            view.startEdit(str(self.projectId), "days")
            self.setEditorText(view, "10")
            self.assertTrue(view.finishEdit())
            self.assertEqual(view.table.get_children()[:2], (str(second), str(self.projectId)))
            view.tableFilter.text.set("zebra")
            self.assertEqual(view.table.get_children(), ("__new",))
            view.tableFilter.text.set("roof")
            view.startEdit(str(self.projectId), "project")
            self.setEditorText(view, "Garden")
            self.assertTrue(view.finishEdit())
            self.assertEqual(view.table.get_children(), ("__new",))
            view.tableFilter.text.set("")
            self.assertEqual(view.table.get_children()[:2], (str(second), str(self.projectId)))

    def testUnchangedTicketQuantityDoesNotRewriteItems(self):
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [Item("Tile", ticketId=ticketId)])
        view = TicketsView(self.root, self.connection, Mock())
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch.object(
                view, "saveScopeItems") as save, patch("showTickets.openComboboxPopup"):
            view.startItemEdit("0", "units")
            view.moveTableEdit(view.finishItemEdit)
        self.assertEqual((view.editorItem, view.editorColumn), ("0", "supplier"))
        save.assert_not_called()
        view.onChange.assert_not_called()
        view.cancelItemEdit()

    def testEnterContinuesNewRowsAndSingleColumnTables(self):
        materials = ProjectMaterialsView(self.root, self.connection, self.projectId, lambda: None)
        with patch.object(materials.table, "bbox", return_value=(0, 0, 180, 22)):
            materials.startEdit("__new", "material")
            self.setEditorText(materials, "Tiles")
            materials.moveTableEdit(materials.finishEdit)
            identifier = str(materialRows(self.connection, self.projectId)[0].identifier)
            self.assertEqual((materials.editorItem, materials.editorColumn), (identifier, "budget"))
            materials.cancelEdit()

        suppliers = SuppliersView(self.root, self.connection, lambda: None)
        with patch.object(suppliers.table, "bbox", return_value=(0, 0, 180, 22)):
            suppliers.startEdit("__new")
            self.setEditorText(suppliers, "Builder")
            suppliers.moveTableEdit(suppliers.finishEdit)
            self.assertEqual((suppliers.editorItem, suppliers.editorColumn), ("__new", "supplier"))
            suppliers.cancelEdit()

    def testEnterSkipsTicketTotalAndStartsNextRow(self):
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [Item("Tile", ticketId=ticketId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("0", "unitPrice")
            view.moveTableEdit(view.finishItemEdit)
            self.assertEqual((view.editorItem, view.editorColumn), ("0", "project"))
            view.cancelItemEdit()
            view.startItemEdit("0", "material")
            view.moveTableEdit(view.finishItemEdit)
            self.assertEqual((view.editorItem, view.editorColumn), ("__new", "product"))
            self.assertEqual(view.draftItem.ticketId, ticketId)
            self.assertEqual(view.table.set("__new", "ticket"), view.ticketDisplayName(ticketId))
            view.cancelItemEdit()

    def testTicketNavigationUsesPrecedingVisibleRowTicket(self):
        ticketIds = []
        for description in ("First", "Second"):
            movementId = self.connection.execute(
                "INSERT INTO movements (date, type, description, cents) "
                "VALUES ('2026-12-03', 'Gasto', ?, -10000)", (description,)).lastrowid
            ticketIds.append(ensureTicket(self.connection, movementId))
            saveTicketItems(self.connection, ticketIds[-1], [
                Item(description, ticketId=ticketIds[-1])])
        view = TicketsView(self.root, self.connection, lambda: None)
        view.showAllMovementTickets()
        preceding = next(str(index) for index, item in enumerate(view.items)
                         if item.ticketId == ticketIds[0])
        view.tableFilter.setColumnFilter("ticket", {view.ticketDisplayName(ticketIds[0])})
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit(preceding, "material")
            view.moveTableEdit(view.finishItemEdit)
            self.assertEqual((view.editorItem, view.editorColumn), ("__new", "product"))
            self.assertEqual(view.draftItem.ticketId, ticketIds[0])
            self.assertEqual(view.table.set("__new", "ticket"), view.ticketDisplayName(ticketIds[0]))
            self.assertFalse(any(view.table.set("__new", column)
                                 for column in view.table["columns"] if column != "ticket"))
            view.cancelItemEdit()

    def testAllTicketsIncludesStandaloneItemsAndEmptyTickets(self):
        movementId = self.connection.execute(
            "INSERT INTO movements (date, type, description, cents) "
            "VALUES ('2026-12-03', 'Gasto', 'Shop', -10000)").lastrowid
        movementTicket = ensureTicket(self.connection, movementId)
        standaloneTicket = ensureTicket(self.connection, None)
        emptyTicket = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, movementTicket, [Item("Movement item", ticketId=movementTicket)])
        saveTicketItems(self.connection, standaloneTicket, [Item("Standalone item", ticketId=standaloneTicket)])
        view = TicketsView(self.root, self.connection, lambda: None)
        view.ticketChoice.set(view.allMovementsLabel)
        view.selectTicket()
        self.assertEqual(set(view.scopeTicketIds), {movementTicket, standaloneTicket, emptyTicket})
        self.assertEqual({item.concept for item in view.items}, {"Movement item", "Standalone item"})
        emptyRow = f"ticket:{emptyTicket}"
        self.assertEqual(view.table.set(emptyRow, "ticket"), view.ticketDisplayName(emptyTicket))
        self.assertEqual(view.ticketChoice.get(), "All tickets (3 tickets)")
        view.refresh()
        self.assertTrue(view.table.exists(emptyRow))
        view.table.selection_set(emptyRow)
        view.editItemSelection()
        self.assertEqual(view.currentTicket.identifier, emptyTicket)
        self.assertEqual(view.scopeTicketIds, [emptyTicket])
        self.assertEqual(view.draftItem.ticketId, emptyTicket)

    def testAllTicketsSkipsEmptyTicketsDuringEditingAndItemDeletion(self):
        ticketId = ensureTicket(self.connection, None)
        emptyTicket = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [Item("Standalone item", ticketId=ticketId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        view.showAllMovementTickets()
        emptyRow = f"ticket:{emptyTicket}"
        view.table.selection_set(emptyRow)
        with patch("showTickets.messagebox.askyesno") as confirm:
            view.deleteItems()
        confirm.assert_not_called()
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("0", "material")
            view.moveTableEdit(view.finishItemEdit)
            self.assertEqual((view.editorItem, view.editorColumn), ("__new", "product"))
            self.assertEqual(view.draftItem.ticketId, ticketId)
            view.cancelItemEdit()

    def testAllTicketsActionsUseSelectedTicket(self):
        first = ensureTicket(self.connection, None)
        second = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, first, [Item("First", ticketId=first)])
        view = TicketsView(self.root, self.connection, lambda: None)
        view.showAllMovementTickets()
        view.table.selection_set(f"ticket:{second}")
        with patch.object(view, "openMovementTicketChooser") as chooser:
            view.assignCurrentTicketMovement()
        chooser.assert_called_once_with(second)
        view.table.selection_set(("0", f"ticket:{second}"))
        with patch("showTickets.messagebox.showinfo") as warning, patch(
                "showTickets.messagebox.askyesno") as confirm:
            view.deleteSelected()
        warning.assert_called_once()
        confirm.assert_not_called()
        view.table.selection_set(f"ticket:{second}")
        with patch("showTickets.messagebox.askyesno", return_value=True):
            view.deleteSelected()
        self.assertEqual(self.connection.execute(
            "SELECT id FROM tickets ORDER BY id").fetchall(), [(first,)])
        self.assertEqual(loadTicketItems(self.connection, first)[0].concept, "First")

    def testAllTicketsShowsStandaloneTicketAfterMovingLastItem(self):
        first = ensureTicket(self.connection, None)
        second = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, first, [Item("First", ticketId=first)])
        view = TicketsView(self.root, self.connection, lambda: None)
        view.showAllMovementTickets()
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("0", "ticket")
        view.editor.set(view.ticketDisplayName(second))
        self.assertTrue(view.finishItemEdit())
        self.assertTrue(view.table.exists(f"ticket:{first}"))
        self.assertFalse(view.table.exists(f"ticket:{second}"))
        self.assertEqual(loadTicketItems(self.connection, second)[0].concept, "First")

    def testTicketNavigationKeysPrefillTicketAndSaveProduct(self):
        movementId = self.connection.execute(
            "INSERT INTO movements (date, type, description, cents) "
            "VALUES ('2026-12-03', 'Gasto', 'Hardware', -10000)").lastrowid
        ticketId = ensureTicket(self.connection, movementId)
        saveTicketItems(self.connection, ticketId, [Item("Original", ticketId=ticketId)])
        saveProduct(self.connection, "Tile", "units", "1")
        self.root.geometry("1200x300")
        self.root.deiconify()
        for key in ("Return", "Tab"):
            with self.subTest(key=key), patch("showTickets.openComboboxPopup"):
                view = TicketsView(self.root, self.connection, lambda: None)
                view.pack(fill="both", expand=True)
                self.root.update()
                last = str(len(view.items) - 1)
                view.startItemEdit(last, "material")
                view.editor.focus_force()
                self.root.update()
                view.editor.event_generate(f"<{key}>")
                self.root.update()
                self.assertEqual((view.editorItem, view.editorColumn), ("__new", "product"))
                self.assertEqual(view.draftItem.ticketId, ticketId)
                self.assertIn("Hardware", view.table.set("__new", "ticket"))
                view.editor.set("Tile")
                self.assertTrue(view.finishItemEdit())
                self.assertEqual(loadTicketItems(self.connection, ticketId)[-1].concept, "Tile")
                view.destroy()

    def testTicketNavigationPreservesDraftChoiceAndHiddenProduct(self):
        first = ensureTicket(self.connection, None)
        second = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, first, [Item("Original", ticketId=first)])
        view = TicketsView(self.root, self.connection, lambda: None)
        view.ticketChoice.set(next(label for label, identifier in view.ticketLabels.items()
                                   if identifier == first))
        view.selectTicket()
        view.draftItem.ticketId = second
        view.renderItems()
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("0", "material")
            view.moveTableEdit(view.finishItemEdit)
            self.assertEqual((view.editorItem, view.editorColumn), ("__new", "product"))
            self.assertEqual(view.draftItem.ticketId, second)
            view.cancelItemEdit()
            view.table["displaycolumns"] = ("ticket", "material")
            view.startItemEdit("0", "material")
            view.moveTableEdit(view.finishItemEdit)
            self.assertEqual((view.editorItem, view.editorColumn), ("__new", "ticket"))
            self.assertEqual(view.draftItem.ticketId, second)
            view.cancelItemEdit()

    def testEnterOnTicketProductPopupSavesSelectionAndAdvances(self):
        ticketId = ensureTicket(self.connection, None)
        productId = saveProduct(self.connection, "Tile", "m2", "10")
        view = TicketsView(self.root, self.connection, lambda: None)
        view.pack(fill="both", expand=True)
        self.root.deiconify()
        self.root.update()
        view.startItemEdit("__new", "product")
        self.root.update()
        editor = view.editor
        popup = editor.tk.call("ttk::combobox::PopdownWindow", editor)
        listbox = f"{popup}.f.l"
        editor.tk.call(listbox, "selection", "clear", 0, "end")
        editor.tk.call(listbox, "selection", "set", 0)
        editor.tk.call("focus", "-force", listbox)
        editor.tk.call("event", "generate", listbox, "<Return>")
        self.root.update()
        self.assertEqual((view.editorItem, view.editorColumn), ("0", "units"))
        self.assertEqual(view.items[0].productId, productId)
        self.assertEqual(view.items[0].ticketId, ticketId)
        view.cancelItemEdit()

    def testClickingCatalogProductEditsQuantityOnSameRow(self):
        ticketId = ensureTicket(self.connection, None)
        productId = saveProduct(self.connection, "Tile", "m2", "10")
        saveTicketItems(self.connection, ticketId, [Item("Original", ticketId=ticketId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        view.pack(fill="both", expand=True)
        self.root.geometry("1600x300")
        self.root.deiconify()
        self.root.update()
        for row in ("0", "__new"):
            with self.subTest(row=row):
                view.startItemEdit(row, "product")
                self.root.update()
                editor = view.editor
                popup = editor.tk.call("ttk::combobox::PopdownWindow", editor)
                listbox = f"{popup}.f.l"
                editor.tk.call("event", "generate", listbox, "<ButtonPress-1>", "-x", 5, "-y", 5)
                editor.tk.call("event", "generate", listbox, "<ButtonRelease-1>", "-x", 5, "-y", 5)
                self.root.update()
                index = "0" if row == "0" else "1"
                self.assertEqual((view.editorItem, view.editorColumn), (index, "units"))
                self.assertEqual(view.items[int(index)].productId, productId)
                self.assertEqual(loadTicketItems(self.connection, ticketId)[int(index)].productId, productId)
                view.cancelItemEdit()

    def testProductClickKeepsEditorWhenSavingFails(self):
        ticketId = ensureTicket(self.connection, None)
        saveProduct(self.connection, "Tile", "units", "10")
        view = TicketsView(self.root, self.connection, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("__new", "product")
        editor = view.editor
        editor.set(next(iter(view.products)))
        with patch.object(view, "saveScopeItems", side_effect=sqlite3.OperationalError("Write failed")), patch(
                "showTickets.messagebox.showerror") as error:
            self.assertFalse(view.applyProduct(SimpleNamespace()))
        error.assert_called_once()
        self.assertIs(view.editor, editor)
        self.assertEqual(view.editorColumn, "product")
        self.assertEqual(loadTicketItems(self.connection, ticketId), [])
        self.assertIsNone(view.selectedProductId)
        view.cancelItemEdit()

    def testProductClickDoesNotOpenHiddenQuantity(self):
        ticketId = ensureTicket(self.connection, None)
        productId = saveProduct(self.connection, "Tile", "units", "10")
        view = TicketsView(self.root, self.connection, lambda: None)
        view.table["displaycolumns"] = ("ticket", "product", "supplier")
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("__new", "product")
        view.editor.set(next(iter(view.products)))
        self.assertTrue(view.applyProduct(SimpleNamespace()))
        self.assertIsNone(view.editor)
        self.assertEqual(loadTicketItems(self.connection, ticketId)[0].productId, productId)

    def testProjectBudgetIsReadOnlyAndTracksMaterials(self):
        saveMaterial(self.connection, self.projectId, "Tiles", budget="20")
        view = ProjectsView(self.root, self.connection, lambda: None, Mock())
        self.assertEqual(view.table["columns"][:3], ("project", "days", "estimated"))
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)):
            view.startEdit(str(self.projectId), "estimated")
            self.assertIsNone(view.editor)
            view.startEdit(str(self.projectId), "days")
            self.setEditorText(view, "12")
            self.assertTrue(view.finishEdit())
            self.assertEqual(view.table.item(str(self.projectId), "values")[:3],
                             ("Roof", "12", formatAmount(2000)))
            saveMaterial(self.connection, self.projectId, "Glue", budget="10")
            self.assertEqual(self.connection.execute(
                "SELECT estimatedCents FROM projects WHERE id = ?",
                (self.projectId,)).fetchone(), (3000,))
            view.refresh()
            self.assertEqual(view.table.set(str(self.projectId), "estimated"), formatAmount(3000))

    def testProjectReadOnlyCellsOpenDetailsOrItems(self):
        onOpen = Mock()
        onOpenTickets = Mock()
        view = ProjectsView(self.root, self.connection, lambda: None, onOpen, onOpenTickets)
        event = Mock(x=10, y=10)
        with patch.object(view.table, "identify_region", return_value="cell"), patch.object(
                view.table, "identify_row", return_value=str(self.projectId)), patch.object(
                view.table, "identify_column", return_value="#1"), patch.object(
                view.table, "column") as column:
            for name in ("estimated", "spent", "remaining", "spentPercent"):
                with self.subTest(column=name):
                    column.return_value = name
                    view.editCell(event)
                    onOpen.assert_called_once_with(self.projectId)
                    onOpen.reset_mock()
            column.return_value = "lines"
            view.editCell(event)
        onOpenTickets.assert_called_once_with(self.projectId)
        onOpen.assert_not_called()
        self.assertIsNone(view.editor)

    def testProjectProgressBarsOpenProjectOnDoubleClick(self):
        onOpen = Mock()
        view = ProjectsView(self.root, self.connection, lambda: None, onOpen, Mock())
        view.pack(fill="both", expand=True)
        self.root.geometry("1400x300")
        self.root.deiconify()
        self.root.update()
        for column in ("spentPercent",):
            with self.subTest(column=column):
                bounds = view.table.bbox(str(self.projectId), column)
                self.assertTrue(bounds)
                cell = next(cell for cell in view.progressCells if (
                    cell.winfo_x(), cell.winfo_y()) == bounds[:2])
                for _ in range(2):
                    cell.event_generate("<ButtonPress-1>", x=5, y=5)
                    cell.event_generate("<ButtonRelease-1>", x=5, y=5)
                self.root.update()
                onOpen.assert_called_once_with(self.projectId)
                onOpen.reset_mock()
                view.drawProgressCells()
                self.root.update_idletasks()

    def testMaterialProgressBarEditsAndUpdatesChart(self):
        materialId = saveMaterial(self.connection, self.projectId, "TILES", budget="20")
        chart = ProjectDetailChartView(self.root, self.connection, self.projectId)
        chart.refresh()
        view = ProjectMaterialsView(self.root, self.connection, self.projectId, chart.refresh)
        view.pack(fill="both", expand=True)
        self.root.geometry("1400x300")
        self.root.deiconify()
        self.root.update()
        spentBounds = view.table.bbox(
            str(materialId), "spentPercent")
        self.assertTrue(any(
            (cell.winfo_x(), cell.winfo_y())
            == spentBounds[:2]
            for cell in view.progressCells))
        bounds = view.table.bbox(str(materialId), "progress")
        cell = next(cell for cell in view.progressCells if (
            cell.winfo_x(), cell.winfo_y()) == bounds[:2])
        for _ in range(2):
            cell.event_generate("<ButtonPress-1>", x=5, y=5)
            if cell.winfo_exists(): cell.event_generate("<ButtonRelease-1>", x=5, y=5)
        self.root.update()
        self.assertEqual((view.editorItem, view.editorColumn), (str(materialId), "progress"))
        self.setEditorText(view, "65")
        self.assertTrue(view.finishEdit())
        self.root.update()
        self.assertEqual(view.table.set(str(materialId), "progress"), "65%")
        self.assertEqual(self.connection.execute(
            "SELECT progress FROM project_materials WHERE id = ?", (materialId,)).fetchone(), (65,))
        self.assertEqual(projectRows(self.connection)[0][4], 65)
        self.assertEqual(chart.materialRows, [])

    def testMaterialProgressRejectsInvalidValuesAndCanBeCancelled(self):
        materialId = saveMaterial(self.connection, self.projectId, "TILES")
        childId = saveMaterial(
            self.connection, self.projectId, "Glue")
        view = ProjectMaterialsView(self.root, self.connection, self.projectId, lambda: None)
        self.assertFalse(
            view.isEditableCell(str(childId), "progress"))
        view.startEdit(str(childId), "progress")
        self.assertIsNone(view.editor)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)):
            view.startEdit(str(materialId), "progress")
        self.assertIsNotNone(view.editor)
        for value in ("101", "-1", "abc"):
            with self.subTest(value=value), patch("showProjectMaterials.messagebox.showerror") as error:
                self.setEditorText(view, value)
                self.assertFalse(view.finishEdit())
                error.assert_called_once()
                self.assertEqual(self.connection.execute(
                    "SELECT progress FROM project_materials WHERE id = ?", (materialId,)).fetchone(), (0,))
                self.assertFalse(view.finishEdit())
                self.assertIsNotNone(view.editor)
        view.cancelEdit()
        self.assertEqual(view.table.set(str(materialId), "progress"), "0%")

    def testProjectEnterSkipsCalculatedProgressToNextRow(self):
        nextId = saveProject(self.connection, "Workshop")
        view = ProjectsView(self.root, self.connection, lambda: None, Mock())
        view.pack(fill="both", expand=True)
        self.root.geometry("1400x300")
        self.root.deiconify()
        self.root.update()
        view.startEdit(str(self.projectId), "days")
        self.setEditorText(view, "2")
        view.moveTableEdit(view.finishEdit)
        self.assertEqual((view.editorItem, view.editorColumn), (str(nextId), "project"))
        view.cancelEdit()

    def testProjectBudgetAndItemsRespondToRealDoubleClicks(self):
        onOpen = Mock()
        onOpenTickets = Mock()
        view = ProjectsView(self.root, self.connection, lambda: None, onOpen, onOpenTickets)
        view.pack(fill="both", expand=True)
        self.root.geometry("1400x300")
        self.root.deiconify()
        self.root.update()
        for column, callback in (("estimated", onOpen), ("lines", onOpenTickets)):
            x, y, width, height = view.table.bbox(str(self.projectId), column)
            for _ in range(2):
                view.table.event_generate("<ButtonPress-1>", x=x + width // 2, y=y + height // 2)
                view.table.event_generate("<ButtonRelease-1>", x=x + width // 2, y=y + height // 2)
            self.root.update()
            callback.assert_called_once_with(self.projectId)

    def testProjectItemsOpenOnlyMatchingTicketLines(self):
        otherId = saveProject(self.connection, "Garden")
        materialId = saveMaterial(self.connection, self.projectId, "Roof material")
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [
            Item("Roof item", projectId=self.projectId, ticketId=ticketId),
            Item("Garden item", projectId=otherId, ticketId=ticketId),
            Item("Unassigned", ticketId=ticketId)])
        otherTicketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, otherTicketId, [
            Item("Other ticket", projectId=otherId, ticketId=otherTicketId)])
        movementId = self.connection.execute(
            "INSERT INTO movements (date, type, description, cents) "
            "VALUES ('2026-12-03', 'Gasto', 'Material movement', -500)").lastrowid
        ensureTicket(self.connection, movementId)
        self.connection.execute(
            "INSERT INTO project_material_movements (materialId, movementId) VALUES (?, ?)",
            (materialId, movementId))
        tabs = ttk.Notebook(self.root)
        projectsFrame = ttk.Frame(tabs)
        ticketsFrame = ttk.Frame(tabs)
        tabs.add(projectsFrame, text="Projects")
        tabs.add(ticketsFrame, text="Tickets")
        ticketsView = TicketsView(ticketsFrame, self.connection, lambda: None)
        app = SimpleNamespace(tabs=tabs, ticketsFrame=ticketsFrame, ticketsView=ticketsView)
        view = ProjectsView(
            projectsFrame, self.connection, lambda: None, Mock(),
            lambda projectId: NavigateApplicationMixin.openProjectTickets(app, projectId))
        with patch.object(view.table, "identify_region", return_value="cell"), patch.object(
                view.table, "identify_row", return_value=str(self.projectId)), patch.object(
                view.table, "identify_column", return_value="#9"), patch.object(
                view.table, "column", return_value="lines"):
            view.editCell(Mock(x=10, y=10))
        self.assertEqual(tabs.select(), str(ticketsFrame))
        self.assertEqual(ticketsView.ticketProjectId, self.projectId)
        self.assertEqual(view.table.set(str(self.projectId), "lines"), "1")
        self.assertEqual([item.concept for item in ticketsView.items], ["Roof item"])
        self.assertEqual(ticketsView.scopeTicketIds, [ticketId])
        ticketsView.refresh()
        self.assertEqual([item.concept for item in ticketsView.items], ["Roof item"])
        with patch.object(ticketsView.table, "bbox", return_value=(0, 0, 180, 22)):
            ticketsView.startItemEdit("0", "units")
        self.setEditorText(ticketsView, "2")
        self.assertTrue(ticketsView.finishItemEdit())
        self.assertEqual(
            {item.concept: item.units for item in loadTicketItems(self.connection, ticketId)},
            {"Garden item": "1", "Unassigned": "1", "Roof item": "2"})

    def testPhaseTicketViewIncludesChildDirectMovements(self):
        phase = saveMaterial(
            self.connection, self.projectId, "STRUCTURE")
        child = saveMaterial(
            self.connection, self.projectId, "Tiles")
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [
            Item("Tile item", projectId=self.projectId,
                 materialId=child, ticketId=ticketId)])
        movementId = self.connection.execute(
            "INSERT INTO movements (date, type, description, cents) "
            "VALUES ('2026-12-03', 'Gasto', 'Tile movement', -500)"
        ).lastrowid
        self.connection.execute(
            "INSERT INTO project_material_movements "
            "(materialId, movementId) VALUES (?, ?)",
            (child, movementId))
        view = TicketsView(
            self.root, self.connection, lambda: None)
        self.assertTrue(
            view.showProjectTickets(self.projectId, phase))
        self.assertEqual(
            [item.concept for item in view.items],
            ["Tile item", ""])
        self.assertEqual(view.items[1].materialId, child)

    def testProjectItemsDoNotSwitchTabsWhenTicketEditIsInvalid(self):
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [
            Item("Roof item", projectId=self.projectId, ticketId=ticketId)])
        tabs = ttk.Notebook(self.root)
        projectsFrame = ttk.Frame(tabs)
        ticketsFrame = ttk.Frame(tabs)
        tabs.add(projectsFrame, text="Projects")
        tabs.add(ticketsFrame, text="Tickets")
        ticketsView = TicketsView(ticketsFrame, self.connection, lambda: None)
        with patch.object(ticketsView.table, "bbox", return_value=(0, 0, 180, 22)):
            ticketsView.startItemEdit("0", "units")
        self.setEditorText(ticketsView, "invalid")
        app = SimpleNamespace(tabs=tabs, ticketsFrame=ticketsFrame, ticketsView=ticketsView)
        with patch("showTickets.messagebox.showerror") as error:
            NavigateApplicationMixin.openProjectTickets(app, self.projectId)
        error.assert_called_once()
        self.assertEqual(tabs.select(), str(projectsFrame))
        self.assertIsNotNone(ticketsView.editor)

    def testProjectItemsIncludeCountedDirectMovements(self):
        movementId = self.connection.execute(
            "INSERT INTO movements (date, type, description, cents) "
            "VALUES ('2026-12-03', 'Gasto', 'Roof purchase', -500)").lastrowid
        self.connection.execute(
            "INSERT INTO project_movements (projectId, movementId) VALUES (?, ?)",
            (self.projectId, movementId))
        view = ProjectsView(self.root, self.connection, lambda: None, Mock())
        ticketsView = TicketsView(self.root, self.connection, lambda: None)
        self.assertEqual(view.table.set(str(self.projectId), "lines"), "1")
        self.assertTrue(ticketsView.showProjectTickets(self.projectId))
        self.assertEqual(len(ticketsView.items), 1)
        self.assertEqual(ticketsView.items[0].projectId, self.projectId)
        self.assertEqual(ticketsView.currentTicket.movementId, movementId)

    def testNewProjectTabStaysInTableWithActiveFilter(self):
        onOpen = Mock()
        view = ProjectsView(self.root, self.connection, lambda: None, onOpen)
        view.pack(fill="both", expand=True)
        self.root.deiconify()
        self.root.update()
        view.tableFilter.text.set("no matching project")
        view.startEdit("__new", "project")
        self.setEditorText(view, "Garden")
        view.editor.focus_force()
        self.root.update()
        view.editor.event_generate("<Tab>")
        self.root.update()
        identifier = str(self.connection.execute(
            "SELECT id FROM projects WHERE name = 'Garden'").fetchone()[0])
        self.assertEqual((view.editorItem, view.editorColumn), ("__new", "project"))
        self.assertNotIn(identifier, view.table.get_children())
        self.assertEqual(view.tableFilter.text.get(), "no matching project")
        onOpen.assert_not_called()

    def testProjectBudgetMatchesVisibleMaterialsAfterSplit(self):
        projectId = self.projectId
        materialId = saveMaterial(self.connection, projectId, "Tiles", budget="20")
        ticketId = ensureTicket(self.connection, None)
        def verify(expected):
            rows = materialRows(self.connection, projectId)
            self.assertEqual(sum(row.budgetCents for row in rows), expected)
            self.assertEqual(self.connection.execute(
                "SELECT estimatedCents FROM projects WHERE id = ?", (projectId,)).fetchone(), (expected,))
        verify(2000)
        saveTicketItems(self.connection, ticketId, [Item("Loose", projectId=projectId, ticketId=ticketId)])
        verify(2000)
        saveTicketItems(self.connection, ticketId, [])
        verify(2000)
        deleteMaterial(self.connection, materialId)
        verify(0)

    def testProjectBudgetsFollowItemReassignmentAndTicketDeletion(self):
        first = self.projectId
        second = saveProject(self.connection, "Garden")
        materialId = saveMaterial(self.connection, first, "Tiles", budget="20")
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [
            Item("Loose", unitPriceCents=500, projectId=first, ticketId=ticketId)])
        def verify(firstTotal, secondTotal):
            self.assertEqual(
                dict(self.connection.execute("SELECT id, estimatedCents FROM projects")),
                {first: firstTotal, second: secondTotal})
            for projectId, total in ((first, firstTotal), (second, secondTotal)):
                self.assertEqual(sum(row.budgetCents for row in materialRows(self.connection, projectId)), total)
        verify(2000, 0)
        with self.connection:
            self.connection.execute(
                "UPDATE movement_items SET materialId = ? WHERE ticketId = ?",
                (materialId, ticketId))
        verify(2000, 0)
        with self.connection:
            self.connection.execute(
                "UPDATE movement_items SET projectId = ?, materialId = NULL WHERE ticketId = ?",
                (second, ticketId))
        verify(2000, 500)
        with self.connection:
            self.connection.execute("DELETE FROM tickets WHERE id = ?", (ticketId,))
        verify(2000, 0)

    def testEveryEmptyTableKeepsOneEditableDraftUnderFilters(self):
        for view in self.createViews():
            with self.subTest(view=type(view).__name__):
                view.tableFilter.text.set("nothing matches")
                self.assertEqual(view.table.get_children(), ("__new",))
                view.refresh()
                self.assertEqual(view.table.get_children(), ("__new",))
                self.assertEqual(
                    self.connection.execute("SELECT COUNT(*) FROM tickets").fetchone(), (0,))

    def testFailedValidationKeepsOriginalEditorUntilCorrected(self):
        materialId = saveMaterial(self.connection, self.projectId, "Tiles")
        productId = saveProduct(self.connection, "Tile", "m2", "10")
        supplierId = saveSupplier(self.connection, "Builder")
        saveSupplier(self.connection, "Other")
        views = self.createViews()
        cases = [
            (views[0], str(self.projectId), "days", "invalid"),
            (views[1], str(materialId), "budget", "invalid"),
            (views[2], str(productId), "unitPrice", "invalid"),
            (views[3], str(supplierId), "supplier", "Other")]
        for view, item, column, invalid in cases:
            with self.subTest(view=type(view).__name__), patch.object(
                    view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                    f"{type(view).__module__}.messagebox.showerror") as error:
                if isinstance(view, SuppliersView): view.startEdit(item)
                else: view.startEdit(item, column)
                editor = view.editor
                self.setEditorText(view, invalid)
                if isinstance(view, SuppliersView): view.startEdit("__new")
                else: view.startEdit("__new", column)
                self.assertIs(view.editor, editor)
                self.assertEqual(editor.get(), invalid)
                error.assert_called_once()
                view.cancelEdit()

    def testTicketButtonsCreateTicketAndKeepDeleteButtonsAdjacent(self):
        onChange = Mock()
        view = TicketsView(self.root, self.connection, onChange)
        controls = view.ticketPicker.master
        buttons = [
            widget for widget in controls.pack_slaves()
            if widget.winfo_class() == "TButton"]
        self.assertEqual(
            [button.cget("text") for button in buttons[:5]],
            ["New ticket", "Delete ticket", "Delete items", "Assign movement", "Unassign movement"])
        buttons[0].invoke()
        self.assertEqual(self.connection.execute(
            "SELECT COUNT(*) FROM tickets").fetchone(), (0,))
        self.assertIsNone(view.currentTicket)
        self.assertEqual(view.table.set("__new", "ticket"), "New ticket | No movement")
        onChange.assert_not_called()

    def testPendingTicketNameCanBeAcceptedWithoutCreatingAnEmptyTicket(self):
        saveProduct(self.connection, "Tile", "units", "10")
        view = TicketsView(self.root, self.connection, lambda: None)
        view.openNewTicket()
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"), patch("showTickets.messagebox.askyesno") as confirm:
            view.startItemEdit("__new", "ticket")
            self.assertEqual(view.editor.get(), "New ticket | No movement")
            view.moveTableEdit(view.finishItemEdit)
            self.assertEqual(view.editorColumn, "product")
            self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM tickets").fetchone(), (0,))
            confirm.assert_not_called()
            view.editor.set("Tile")
            self.assertTrue(view.finishItemEdit())
        ticket = view.currentTicket
        self.assertEqual(view.table.set("0", "ticket"), f"Ticket #{ticket.identifier} | No movement")
        self.assertEqual(loadTicketItems(self.connection, ticket.identifier)[0].concept, "Tile")

    def testEmptyNewTicketIsDiscardedWhenChoosingAnotherTicket(self):
        ticketId = ensureTicket(self.connection, None)
        view = TicketsView(self.root, self.connection, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.openNewTicket()
            view.refresh()
            self.root.update_idletasks()
            self.assertEqual(view.editorColumn, "product")
            self.assertIsNone(view.currentTicket)
            label = next(label for label, identifier in view.ticketLabels.items()
                         if identifier == ticketId)
            view.ticketChoice.set(label)
            view.selectTicket()
            self.root.update_idletasks()
        self.assertEqual(view.currentTicket.identifier, ticketId)
        self.assertEqual(self.connection.execute(
            "SELECT id FROM tickets").fetchall(), [(ticketId,)])
        self.assertIsNone(view.editor)

    def testNewTicketIsSavedWhenAddingFirstProduct(self):
        oldTicketId = ensureTicket(self.connection, None)
        saveProduct(self.connection, "Tile", "units", "10", "Builder")
        view = TicketsView(self.root, self.connection, lambda: None)
        view.openNewTicket()
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("__new", "product")
        view.editor.set("Tile")
        self.assertTrue(view.finishItemEdit())
        self.assertIsNotNone(view.currentTicket)
        self.assertNotEqual(view.currentTicket.identifier, oldTicketId)
        self.assertEqual(
            [item.concept for item in loadTicketItems(
                self.connection, view.currentTicket.identifier)], ["Tile"])
        self.assertEqual(self.connection.execute(
            "SELECT supplier FROM tickets WHERE id = ?",
            (view.currentTicket.identifier,)).fetchone(), ("Builder",))
        self.assertEqual(self.connection.execute(
            "SELECT COUNT(*) FROM tickets").fetchone(), (2,))

    def testSwitchingTicketsSavesTypedProductThenOpensSelection(self):
        oldTicketId = ensureTicket(self.connection, None)
        saveProduct(self.connection, "Tile", "units", "10")
        view = TicketsView(self.root, self.connection, lambda: None)
        label = next(label for label, identifier in view.ticketLabels.items()
                     if identifier == oldTicketId)
        view.openNewTicket()
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("__new", "product")
        view.editor.set("Tile")
        view.ticketChoice.set(label)
        view.selectTicket()
        self.assertEqual(view.currentTicket.identifier, oldTicketId)
        otherTicketId = self.connection.execute(
            "SELECT id FROM tickets WHERE id != ?", (oldTicketId,)).fetchone()[0]
        self.assertEqual(
            [item.concept for item in loadTicketItems(self.connection, otherTicketId)], ["Tile"])

    def testChoosingExistingTicketFromNewDraftKeepsItsItems(self):
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [Item("Existing", ticketId=ticketId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        view.openNewTicket()
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("__new", "ticket")
        view.editor.set(view.ticketDisplayName(ticketId))
        self.assertTrue(view.finishItemEdit())
        self.assertEqual(view.currentTicket.identifier, ticketId)
        self.assertFalse(view.pendingNewTicket)
        self.assertEqual([item.concept for item in view.items], ["Existing"])
        self.assertEqual(view.draftItem.ticketId, ticketId)
        self.assertEqual(self.connection.execute(
            "SELECT COUNT(*) FROM tickets").fetchone(), (1,))

    def testFailedFirstProductDoesNotLeaveEmptyTicket(self):
        oldTicketId = ensureTicket(self.connection, None)
        saveProduct(self.connection, "Tile", "units", "10")
        view = TicketsView(self.root, self.connection, lambda: None)
        view.openNewTicket()
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("__new", "product")
        view.editor.set("Tile")
        with patch.object(view, "saveScopeItems", side_effect=sqlite3.OperationalError("Write failed")), patch(
                "showTickets.messagebox.showerror") as error:
            self.assertFalse(view.finishItemEdit())
        error.assert_called_once()
        self.assertEqual(self.connection.execute(
            "SELECT id FROM tickets").fetchall(), [(oldTicketId,)])
        self.assertIsNone(view.currentTicket)
        self.assertTrue(view.pendingNewTicket)
        self.assertTrue(view.finishItemEdit())
        self.assertEqual(loadTicketItems(
            self.connection, view.currentTicket.identifier)[0].concept, "Tile")

    def testSupplierAloneDoesNotCreateTicketOrAddProducts(self):
        saveProduct(self.connection, "Tile", "units", "10", "Builder")
        view = TicketsView(self.root, self.connection, lambda: None)
        view.openNewTicket()
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("__new", "supplier")
        view.editor.set("Builder")
        with patch("showTickets.messagebox.askyesno") as confirm:
            self.assertTrue(view.finishItemEdit())
        confirm.assert_not_called()
        self.assertIsNone(view.currentTicket)
        self.assertEqual(view.draftItem.supplier, "Builder")
        self.assertEqual(self.connection.execute(
            "SELECT COUNT(*) FROM tickets").fetchone(), (0,))

    def testChangingSupplierDoesNotOfferOtherProducts(self):
        ticketId = ensureTicket(self.connection, None)
        saveProduct(self.connection, "Teja arabe", "units", "1", "Leroy")
        saveTicketItems(self.connection, ticketId, [
            Item("Mallazo", supplier="Obramat", ticketId=ticketId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("0", "supplier")
        view.editor.set("Leroy")
        with patch("showTickets.messagebox.askyesno") as confirm, patch(
                "showTickets.showNewProductDecision") as createProduct:
            self.assertTrue(view.finishItemEdit())
        confirm.assert_not_called()
        createProduct.assert_not_called()
        items = loadTicketItems(self.connection, ticketId)
        self.assertEqual([(item.concept, item.supplier) for item in items], [("Mallazo", "Leroy")])

    def testNewProductDialogStaysInsideProgramWindow(self):
        view = TicketsView(self.root, self.connection, lambda: None)
        view.pack(fill="both", expand=True)
        self.root.geometry("800x500+120+90")
        self.root.deiconify()
        self.root.update()
        existing = set(self.root.winfo_children())
        observed = {}
        def inspectDialog():
            children = [child for child in self.root.winfo_children() if child not in existing]
            dialog = children[0] if children else next(
                child for child in view.winfo_children() if isinstance(child, tk.Toplevel))
            observed["embedded"] = dialog.master is self.root and not isinstance(dialog, tk.Toplevel)
            observed["inside"] = (
                dialog.winfo_rootx() >= self.root.winfo_rootx()
                and dialog.winfo_rooty() >= self.root.winfo_rooty()
                and dialog.winfo_rootx() + dialog.winfo_width() <= self.root.winfo_rootx() + self.root.winfo_width()
                and dialog.winfo_rooty() + dialog.winfo_height() <= self.root.winfo_rooty() + self.root.winfo_height())
            actions = dialog.winfo_children()[0].winfo_children()[-1]
            next(button for button in actions.winfo_children() if button.cget("text") == "Yes").invoke()
        self.root.after(20, inspectDialog)
        self.assertTrue(showNewProductDecision(view, "New tile"))
        self.assertTrue(observed["embedded"])
        self.assertTrue(observed["inside"])

    def testNewProductDialogExplainsReasonInRed(self):
        view = TicketsView(self.root, self.connection, lambda: None)
        existing = set(self.root.winfo_children())
        observed = {}
        def inspectDialog():
            dialog = next(child for child in self.root.winfo_children() if child not in existing)
            frame = dialog.winfo_children()[0]
            labels = [child for child in frame.winfo_children() if isinstance(child, ttk.Label)]
            observed["reason"] = labels[1].cget("text")
            observed["color"] = str(labels[1].cget("foreground"))
            observed["modal"] = self.root.grab_current() is dialog
            actions = frame.winfo_children()[-1]
            next(button for button in actions.winfo_children()
                 if button.cget("text") == "Yes").invoke()
        self.root.after(20, inspectDialog)
        self.assertTrue(showNewProductDecision(view, "New tile"))
        self.assertIn("New tile", observed["reason"])
        self.assertIn("No product named", observed["reason"])
        self.assertIn("exists in Products", observed["reason"])
        self.assertEqual(observed["color"], "#b42318")
        self.assertTrue(observed["modal"])
        self.assertIsNone(self.root.grab_current())
        def declineDialog():
            dialog = next(child for child in self.root.winfo_children() if child not in existing)
            actions = dialog.winfo_children()[0].winfo_children()[-1]
            next(button for button in actions.winfo_children()
                 if button.cget("text") == "No").invoke()
        self.root.after(20, declineDialog)
        self.assertFalse(showNewProductDecision(view, "Another tile"))
        self.assertIsNone(self.root.grab_current())

    def testNewProductDialogSupportsKeyboardWithoutLeavingProgram(self):
        view = TicketsView(self.root, self.connection, lambda: None)
        view.pack(fill="both", expand=True)
        self.root.geometry("800x500+120+90")
        self.root.deiconify()
        self.root.update()
        self.root.focus_force()
        existing = set(self.root.winfo_children())
        focused = []
        def press(key):
            dialog = next(child for child in self.root.winfo_children() if child not in existing)
            yes = next(button for button in dialog.winfo_children()[0].winfo_children()[-1].winfo_children()
                       if button.cget("text") == "Yes")
            focused.append(self.root.focus_get() is yes)
            yes.event_generate(key)
        self.root.after(20, lambda: press("<Return>"))
        self.assertTrue(showNewProductDecision(view, "New tile"))
        self.root.after(20, lambda: press("<Escape>"))
        self.assertFalse(showNewProductDecision(view, "Another tile"))
        self.assertEqual(focused, [True, True])
        self.assertIsNone(self.root.grab_current())

    def testNewProductDialogFitsDetachedProgramWindow(self):
        owner = tk.Toplevel(self.root)
        owner.geometry("340x230+140+100")
        view = TicketsView(owner, self.connection, lambda: None)
        view.pack(fill="both", expand=True)
        owner.update()
        existing = set(owner.winfo_children())
        observed = {}
        def declineDialog():
            dialog = next(child for child in owner.winfo_children() if child not in existing)
            observed["owner"] = dialog.master is owner
            observed["inside"] = (
                dialog.winfo_rootx() >= owner.winfo_rootx()
                and dialog.winfo_rooty() >= owner.winfo_rooty()
                and dialog.winfo_rootx() + dialog.winfo_width() <= owner.winfo_rootx() + owner.winfo_width()
                and dialog.winfo_rooty() + dialog.winfo_height() <= owner.winfo_rooty() + owner.winfo_height())
            actions = dialog.winfo_children()[0].winfo_children()[-1]
            next(button for button in actions.winfo_children() if button.cget("text") == "No").invoke()
        owner.after(20, declineDialog)
        self.assertFalse(showNewProductDecision(view, "Long product name " * 4))
        self.assertTrue(observed["owner"])
        self.assertTrue(observed["inside"])
        owner.destroy()

    def testTicketCreatesProductWithEmbeddedConfirmation(self):
        ticketId = ensureTicket(self.connection, None)
        view = TicketsView(self.root, self.connection, lambda: None)
        view.pack(fill="both", expand=True)
        self.root.geometry("800x500+120+90")
        self.root.deiconify()
        self.root.update()
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("__new", "product")
        view.editor.set("New tile")
        existing = set(self.root.winfo_children())
        def acceptDialog():
            dialog = next(child for child in self.root.winfo_children() if child not in existing)
            actions = dialog.winfo_children()[0].winfo_children()[-1]
            next(button for button in actions.winfo_children() if button.cget("text") == "Yes").invoke()
        self.root.after(20, acceptDialog)
        self.assertTrue(view.finishItemEdit())
        self.assertEqual(loadTicketItems(self.connection, ticketId)[0].concept, "New tile")
        self.assertEqual(self.connection.execute(
            "SELECT concept FROM products WHERE concept = 'New tile'").fetchone(), ("New tile",))
        self.assertIsNone(self.root.grab_current())

    def testMovementTicketDraftIsBlankAfterLastDeletion(self):
        movementId = self.connection.execute(
            "INSERT INTO movements (date, type, description, cents) "
            "VALUES ('2026-12-03', 'Gasto', 'Hardware', -1000)").lastrowid
        ticketId = ensureTicket(self.connection, movementId)
        saveTicketItems(self.connection, ticketId, [Item("Tile", ticketId=ticketId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        self.assertFalse(any(view.table.item("__new", "values")))
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)):
            view.startItemEdit("0", "units")
        editor = view.editor
        view.table.selection_set("0")
        with patch("showTickets.messagebox.askyesno", return_value=True):
            view.deleteItems()
        self.assertIsNone(view.editor)
        self.assertFalse(editor.winfo_exists())
        self.assertEqual(view.table.get_children(), ("__new",))
        self.assertFalse(any(view.table.item("__new", "values")))
        self.assertEqual(loadTicketItems(self.connection, ticketId), [])
        view.refresh()
        self.assertFalse(any(view.table.item("__new", "values")))
        with patch("showTickets.messagebox.askyesno", return_value=True):
            view.deleteSelected()
        self.assertEqual(view.table.get_children(), ("__new",))
        self.assertEqual(view.table.set("__new", "ticket"), "")

    def testDeleteTicketDraftClearsAllCellsWithoutDeletingTicket(self):
        movementId = self.connection.execute(
            "INSERT INTO movements (date, type, description, cents) "
            "VALUES ('2026-12-03', 'Gasto', 'Hardware', -1000)").lastrowid
        ticketId = ensureTicket(self.connection, movementId)
        view = TicketsView(self.root, self.connection, lambda: None)
        self.assertTrue(view.table.set("__new", "ticket"))
        view.table.selection_set("__new")
        view.deleteItems()
        self.assertFalse(any(view.table.item("__new", "values")))
        view.refresh()
        self.assertFalse(any(view.table.item("__new", "values")))
        self.assertEqual(self.connection.execute(
            "SELECT movementId FROM tickets WHERE id = ?", (ticketId,)).fetchone(), (movementId,))

    def testDeleteTicketItemRemovesOnlySelectedRow(self):
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [
            Item("First", ticketId=ticketId), Item("Second", ticketId=ticketId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        view.table.selection_set("0")
        with patch("showTickets.messagebox.askyesno", return_value=True):
            view.deleteItems()
        self.assertEqual([item.concept for item in loadTicketItems(self.connection, ticketId)], ["Second"])
        self.assertEqual(view.table.get_children(), ("0", "__new"))
        self.assertFalse(any(view.table.item("__new", "values")))

    def testClearedTicketDraftCanBeReusedAndOtherScopeKeepsDefaults(self):
        first = ensureTicket(self.connection, None)
        second = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, first, [Item("First", ticketId=first)])
        saveProduct(self.connection, "Tile", "units", "1")
        view = TicketsView(self.root, self.connection, lambda: None)
        view.selectTicketRecord(first)
        view.table.selection_set("0")
        with patch("showTickets.messagebox.askyesno", return_value=True):
            view.deleteItems()
        self.assertFalse(any(view.table.item("__new", "values")))
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("__new", "product")
            view.editor.set("Tile")
            self.assertTrue(view.finishItemEdit())
        self.assertEqual(loadTicketItems(self.connection, first)[0].concept, "Tile")
        view.selectTicketRecord(second)
        self.assertEqual(view.draftItem.ticketId, second)
        self.assertEqual(view.table.set("__new", "ticket"), view.ticketDisplayName(second))

    def testDeletePendingTicketDraftDoesNotCreateTicket(self):
        view = TicketsView(self.root, self.connection, lambda: None)
        view.openNewTicket()
        view.table.selection_set("__new")
        view.deleteItems()
        self.assertFalse(any(view.table.item("__new", "values")))
        view.refresh()
        self.assertFalse(any(view.table.item("__new", "values")))
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM tickets").fetchone(), (0,))

    def testTicketDraftCanCreateFirstTicketAndPersistItem(self):
        saveProduct(self.connection, "Tile", "m2", "10")
        view = TicketsView(self.root, self.connection, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("__new", "product")
        self.assertIsNotNone(view.editor)
        self.setEditorText(view, "Tile")
        self.assertTrue(view.finishItemEdit())
        self.assertIsNotNone(view.currentTicket)
        self.assertEqual(
            loadTicketItems(self.connection, view.currentTicket.identifier)[0].concept, "Tile")
        self.assertEqual(len(view.table.get_children()), 2)
        view.refresh()
        self.assertEqual(len(view.table.get_children()), 2)

    def testTicketDefaultsToOnlyProjectForSuccessiveItems(self):
        saveProduct(self.connection, "Tile", "m2", "10")
        view = TicketsView(self.root, self.connection, lambda: None)
        self.assertEqual(view.draftItem.projectId, self.projectId)
        self.assertEqual(view.table.set("__new", "project"), "Roof")
        for _ in range(2):
            with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                    "showTickets.openComboboxPopup"):
                view.startItemEdit("__new", "product")
            self.setEditorText(view, "Tile")
            self.assertTrue(view.finishItemEdit())
            view.refresh()
        items = loadTicketItems(self.connection, view.currentTicket.identifier)
        self.assertEqual([item.projectId for item in items], [self.projectId] * 2)

    def testTicketProductDefaultsToFirstProjectWhenNoPriorAssignment(self):
        for count in (0, 2):
            with self.subTest(projectCount=count):
                connection = openDatabase(":memory:")
                try:
                    for index in range(count):
                        saveProject(connection, f"Project {index}")
                    saveProduct(connection, "Tile", "units", "0")
                    ticketId = ensureTicket(connection, None)
                    view = TicketsView(self.root, connection, lambda: None)
                    self.assertIsNone(view.draftItem.projectId)
                    with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                            "showTickets.openComboboxPopup"):
                        view.startItemEdit("__new", "product")
                    view.editor.set("Tile")
                    self.assertTrue(view.finishItemEdit())
                    item = loadTicketItems(connection, ticketId)[0]
                    self.assertEqual(item.projectId, next(iter(view.projects.values()), None))
                    view.destroy()
                finally:
                    connection.close()

    def testTicketProductInheritsLastAssignedProjectWhenLaterItemIsUnassigned(self):
        saveProject(self.connection, "Garden")
        saveProduct(self.connection, "Tile", "units", "0")
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [
            Item("Assigned", projectId=self.projectId), Item("Unassigned")])
        view = TicketsView(self.root, self.connection, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("1", "product")
        view.editor.set("Tile")
        self.assertTrue(view.finishItemEdit())
        self.assertEqual(loadTicketItems(self.connection, ticketId)[1].projectId, self.projectId)

    def testNewTicketProductUsesLastAssignedProjectNotUnassignedLastLine(self):
        saveProject(self.connection, "Garden")
        saveProduct(self.connection, "Tile", "units", "0")
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [
            Item("Assigned", projectId=self.projectId), Item("Unassigned")])
        view = TicketsView(self.root, self.connection, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("__new", "product")
        view.editor.set("Tile")
        self.assertTrue(view.finishItemEdit())
        self.assertEqual(loadTicketItems(self.connection, ticketId)[-1].projectId, self.projectId)

    def testChangingTicketProductPreservesExistingProject(self):
        saveProject(self.connection, "Garden")
        saveProduct(self.connection, "Tile", "units", "0")
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [Item("Original", projectId=self.projectId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("0", "product")
        view.editor.set("Tile")
        self.assertTrue(view.finishItemEdit())
        self.assertEqual(loadTicketItems(self.connection, ticketId)[0].projectId, self.projectId)

    def testDefaultProjectStillRequestsBudgetConfirmation(self):
        projectId = saveProject(self.connection, "Garden")
        saveMaterial(self.connection, projectId, "Plants", budget="1")
        saveProduct(self.connection, "Tile", "units", "2")
        ticketId = ensureTicket(self.connection, None)
        view = TicketsView(self.root, self.connection, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("__new", "product")
        view.editor.set("Tile")
        with patch("showTickets.messagebox.askyesno", return_value=False) as confirm:
            self.assertFalse(view.finishItemEdit())
        self.assertIn("Garden", confirm.call_args.args[1])
        self.assertEqual(loadTicketItems(self.connection, ticketId), [])
        self.assertIsNone(view.draftItem.projectId)
        with patch("showTickets.messagebox.askyesno", return_value=True):
            self.assertTrue(view.finishItemEdit())
        self.assertEqual(loadTicketItems(self.connection, ticketId)[0].projectId, projectId)

    def testMovementTicketProductDefaultsProject(self):
        saveProject(self.connection, "Garden")
        saveProduct(self.connection, "Tile", "units", "0")
        movementId = self.connection.execute(
            "INSERT INTO movements (date, type, description, cents) "
            "VALUES ('2026-01-01', 'Gasto', 'Tile', -5000)").lastrowid
        view = MovementItemsView(self.root, self.connection, movementId, lambda: None)
        self.addCleanup(lambda: view.window.destroy() if view.window.winfo_exists() else None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showMovementItems.openComboboxPopup"):
            view.startTableEdit("__new", "concept")
        view.editor.set("Tile")
        self.assertTrue(view.finishEdit())
        self.assertEqual(view.items[0].projectId, self.projectId)
        view.items[0].projectId = self.projectId
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showMovementItems.openComboboxPopup"):
            view.startTableEdit("__new", "concept")
        view.editor.set("Tile")
        self.assertTrue(view.finishEdit())
        self.assertEqual(view.items[1].projectId, self.projectId)
        view.save()
        self.assertEqual([item.projectId for item in loadTicketItems(
            self.connection, view.ticket.identifier)], [self.projectId, self.projectId])

    def testTicketItemsInheritTheirOwnTicketsLastProject(self):
        otherProjectId = saveProject(self.connection, "Garden")
        saveProduct(self.connection, "Tile", "m2", "10")
        ticketId = ensureTicket(self.connection, None)
        otherTicketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [
            Item("Existing", projectId=otherProjectId, ticketId=ticketId)])
        saveTicketItems(self.connection, otherTicketId, [
            Item("Other", projectId=self.projectId, ticketId=otherTicketId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        view.ticketChoice.set(next(
            label for label, identifier in view.ticketLabels.items()
            if identifier == ticketId))
        view.selectTicket()
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("__new", "product")
        self.setEditorText(view, "Tile")
        self.assertTrue(view.finishItemEdit())
        self.assertEqual(
            loadTicketItems(self.connection, ticketId)[-1].projectId, otherProjectId)
        view.items.extend(loadTicketItems(self.connection, otherTicketId))
        item = Item("Next", ticketId=ticketId)
        view.applyDefaultAssignment(item)
        self.assertEqual(item.projectId, otherProjectId)
        explicit = Item("Explicit", projectId=self.projectId, ticketId=ticketId)
        view.applyDefaultAssignment(explicit)
        self.assertEqual(explicit.projectId, self.projectId)

    def testTicketProjectEnterPreservesCurrentMaterial(self):
        materialId = saveMaterial(self.connection, self.projectId, "Tiles")
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [
            Item("Original", projectId=self.projectId, materialId=materialId, ticketId=ticketId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("0", "project")
            view.moveTableEdit(view.finishItemEdit)
            self.assertEqual((view.editorColumn, view.editor.get()), ("material", "Tiles"))
            self.assertEqual(loadTicketItems(self.connection, ticketId)[0].materialId, materialId)
            view.cancelItemEdit()

    def testNextTicketLineKeepsMaterialWhenPressingEnterOnProject(self):
        materialId = saveMaterial(self.connection, self.projectId, "Tiles")
        saveProduct(self.connection, "Paint", "units", "10")
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [
            Item("Original", projectId=self.projectId, materialId=materialId, ticketId=ticketId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        view.pack(fill="both", expand=True)
        self.root.geometry("1600x300")
        self.root.deiconify()
        self.root.update()
        self.root.focus_force()
        with patch("showTickets.openComboboxPopup"):
            view.startItemEdit("__new", "product")
            view.editor.set("Paint")
            self.assertTrue(view.finishItemEdit())
            view.startItemEdit("1", "project")
            view.editor.focus_force()
            self.root.update()
            view.editor.event_generate("<Return>")
            self.root.update()
            self.assertEqual((view.editorColumn, view.editor.get()), ("material", "Tiles"))
            self.assertEqual(loadTicketItems(self.connection, ticketId)[-1].materialId, materialId)
            view.cancelItemEdit()

    def testTicketProjectSelectionInheritsLatestMaterialForSameTicket(self):
        otherProjectId = saveProject(self.connection, "Garden")
        firstMaterial = saveMaterial(self.connection, self.projectId, "First")
        latestMaterial = saveMaterial(self.connection, self.projectId, "Latest")
        otherMaterial = saveMaterial(self.connection, self.projectId, "Other ticket")
        ticketId = ensureTicket(self.connection, None)
        otherTicketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [
            Item("First item", projectId=self.projectId, materialId=firstMaterial, ticketId=ticketId),
            Item("Latest item", projectId=self.projectId, materialId=latestMaterial, ticketId=ticketId),
            Item("Garden item", projectId=otherProjectId, ticketId=ticketId)])
        saveTicketItems(self.connection, otherTicketId, [
            Item("Other", projectId=self.projectId, materialId=otherMaterial, ticketId=otherTicketId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        view.showAllMovementTickets()
        index = next(str(index) for index, item in enumerate(view.items) if item.concept == "Garden item")
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit(index, "project")
            view.editor.set("Roof")
            view.moveTableEdit(view.finishItemEdit)
            self.assertEqual((view.editorColumn, view.editor.get()), ("material", "Latest"))
            self.assertEqual(loadTicketItems(self.connection, ticketId)[-1].materialId, latestMaterial)
            view.cancelItemEdit()

    def testTicketDefaultsUseMatchingProjectMaterialEvenAfterAnotherProject(self):
        otherProjectId = saveProject(self.connection, "Garden")
        materialId = saveMaterial(self.connection, self.projectId, "Tiles")
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [
            Item("Tiles item", projectId=self.projectId, materialId=materialId, ticketId=ticketId),
            Item("Garden item", projectId=otherProjectId, ticketId=ticketId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        item = Item("Next", projectId=self.projectId, ticketId=ticketId)
        view.applyDefaultAssignment(item)
        self.assertEqual(item.materialId, materialId)

    def testTicketDefaultsToMatchingProductOrFirstMaterial(self):
        firstMaterial = saveMaterial(self.connection, self.projectId, "First")
        productId = saveProduct(self.connection, "Paint", "units", "4")
        matchingMaterial = saveMaterial(self.connection, self.projectId, "Paint", productId=productId)
        otherProduct = saveProduct(self.connection, "Other", "units", "1")
        ticketId = ensureTicket(self.connection, None)
        view = TicketsView(self.root, self.connection, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"), patch("showTickets.confirmTicketBudget", return_value=True):
            view.startItemEdit("__new", "project")
            view.editor.set("Roof")
            self.assertTrue(view.finishItemEdit())
            self.assertEqual(view.draftItem.materialId, firstMaterial)
            view.startItemEdit("__new", "product")
            view.editor.set("Paint")
            self.assertTrue(view.finishItemEdit())
        self.assertEqual(loadTicketItems(self.connection, ticketId)[0].materialId, matchingMaterial)
        nextItem = Item("Other", projectId=self.projectId, productId=otherProduct,
                        ticketId=ensureTicket(self.connection, None))
        view.applyDefaultAssignment(nextItem)
        self.assertEqual(nextItem.materialId, firstMaterial)

    def testTicketProjectDefaultsSkipLatestSplitAndOtherTickets(self):
        otherProjectId = saveProject(self.connection, "Garden")
        materialId = saveMaterial(self.connection, self.projectId, "Tiles")
        ticketId = ensureTicket(self.connection, None)
        otherTicketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [
            Item("Assigned", projectId=self.projectId, materialId=materialId, ticketId=ticketId),
            Item("Split", projectId=self.projectId, ticketId=ticketId),
            Item("Garden", projectId=otherProjectId, ticketId=ticketId)])
        saveTicketItems(self.connection, otherTicketId, [
            Item("Other", projectId=self.projectId, materialId=materialId, ticketId=otherTicketId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        view.showAllMovementTickets()
        index = next(str(index) for index, item in enumerate(view.items) if item.concept == "Garden")
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit(index, "project")
            view.editor.set("Roof")
            view.moveTableEdit(view.finishItemEdit)
            self.assertEqual(view.editor.get(), "Tiles")
            self.assertEqual(loadTicketItems(self.connection, ticketId)[-1].materialId, materialId)
            view.cancelItemEdit()

    def testTicketProjectFindsMaterialOutsideFilteredScope(self):
        otherProjectId = saveProject(self.connection, "Garden")
        materialId = saveMaterial(self.connection, self.projectId, "Tiles")
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [
            Item("Hidden", projectId=self.projectId, materialId=materialId, supplier="Other", ticketId=ticketId),
            Item("Visible", projectId=otherProjectId, supplier="Builder", ticketId=ticketId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        view.showSupplierTickets("Builder", "items")
        self.assertEqual([item.concept for item in view.items], ["Visible"])
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("0", "project")
            view.editor.set("Roof")
            view.moveTableEdit(view.finishItemEdit)
            self.assertEqual(view.editor.get(), "Tiles")
            self.assertEqual(loadTicketItems(self.connection, ticketId)[-1].materialId, materialId)
            view.cancelItemEdit()

    def testTicketProjectDoesNotInheritMaterialFromAnotherTicket(self):
        otherProjectId = saveProject(self.connection, "Garden")
        materialId = saveMaterial(self.connection, self.projectId, "Tiles")
        ticketId = ensureTicket(self.connection, None)
        otherTicketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [
            Item("Garden", projectId=otherProjectId, ticketId=ticketId)])
        saveTicketItems(self.connection, otherTicketId, [
            Item("Other", projectId=self.projectId, materialId=materialId, ticketId=otherTicketId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        view.showAllMovementTickets()
        index = next(str(index) for index, item in enumerate(view.items) if item.concept == "Garden")
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit(index, "project")
            view.editor.set("Roof")
            view.moveTableEdit(view.finishItemEdit)
            self.assertEqual(view.editor.get(), "Tiles")
            self.assertEqual(loadTicketItems(self.connection, ticketId)[0].materialId, materialId)
            view.cancelItemEdit()

    def testExplicitSplitBeforeProductIsNotReplacedByTicketDefault(self):
        budgetPatch = patch("showTickets.confirmTicketBudget", return_value=True)
        budgetPatch.start()
        self.addCleanup(budgetPatch.stop)
        otherProjectId = saveProject(self.connection, "Garden")
        materialId = saveMaterial(self.connection, self.projectId, "Tiles")
        saveProduct(self.connection, "Paint", "units", "10")
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [
            Item("Assigned", projectId=self.projectId, materialId=materialId, ticketId=ticketId),
            Item("Garden", projectId=otherProjectId, ticketId=ticketId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("__new", "ticket")
            view.editor.set(view.ticketDisplayName(ticketId))
            self.assertTrue(view.finishItemEdit())
            view.startItemEdit("__new", "project")
            view.editor.set("Roof")
            self.assertTrue(view.finishItemEdit())
            view.startItemEdit("__new", "material")
            view.editor.set("Split")
            self.assertTrue(view.finishItemEdit())
            view.startItemEdit("__new", "product")
            view.editor.set("Paint")
            self.assertTrue(view.finishItemEdit())
        self.assertIsNone(loadTicketItems(self.connection, ticketId)[-1].materialId)

    def testFirstTicketItemKeepsExplicitSplitWithMatchingMaterial(self):
        productId = saveProduct(self.connection, "Paint", "units", "2")
        saveMaterial(self.connection, self.projectId, "Paint", productId=productId)
        ticketId = ensureTicket(self.connection, None)
        view = TicketsView(self.root, self.connection, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"), patch("showTickets.confirmTicketBudget", return_value=True):
            view.startItemEdit("__new", "project")
            view.editor.set("Roof")
            self.assertTrue(view.finishItemEdit())
            view.startItemEdit("__new", "material")
            view.editor.set("Split")
            self.assertTrue(view.finishItemEdit())
            view.startItemEdit("__new", "product")
            view.editor.set("Paint")
            self.assertTrue(view.finishItemEdit())
            self.assertIsNone(loadTicketItems(self.connection, ticketId)[0].materialId)
            view.startItemEdit("0", "project")
            self.assertTrue(view.finishItemEdit())
        self.assertIsNone(loadTicketItems(self.connection, ticketId)[0].materialId)

    def testAssigningProjectDoesNotReplaceAnotherItemsExplicitSplit(self):
        productId = saveProduct(self.connection, "Paint", "units", "2")
        materialId = saveMaterial(self.connection, self.projectId, "Paint", productId=productId)
        otherProjectId = saveProject(self.connection, "Garden")
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [
            Item("Paint", projectId=self.projectId, productId=productId, ticketId=ticketId),
            Item("Other", projectId=otherProjectId, ticketId=ticketId)], autoAssignMaterial=False)
        view = TicketsView(self.root, self.connection, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"), patch("showTickets.confirmTicketBudget", return_value=True):
            view.startItemEdit("1", "project")
            view.editor.set("Roof")
            self.assertTrue(view.finishItemEdit())
        items = loadTicketItems(self.connection, ticketId)
        self.assertIsNone(items[0].materialId)
        self.assertEqual(items[1].materialId, materialId)

    def testProjectPropagationDefaultsUnassignedItemsToMaterial(self):
        materialId = saveMaterial(self.connection, self.projectId, "Tiles")
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [Item("First"), Item("Second")])
        view = TicketsView(self.root, self.connection, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"), patch("showTickets.confirmTicketBudget", return_value=True):
            view.startItemEdit("0", "project")
            view.editor.set("Roof")
            self.assertTrue(view.finishItemEdit())
        self.assertEqual([item.materialId for item in loadTicketItems(self.connection, ticketId)],
                         [materialId, materialId])

    def testTicketProjectAssignmentCreatesSelectableVarious(self):
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [
            Item("Paint", unitPriceCents=125, ticketId=ticketId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("0", "project")
            view.editor.set("Roof")
            self.assertTrue(view.finishItemEdit())
            view.startItemEdit("0", "material")
            self.assertEqual(tuple(view.editor.cget("values")), ("Varios",))
            self.assertEqual(view.editor.get(), "Varios")
            view.editor.set("Varios")
            self.assertTrue(view.finishItemEdit())
        various = materialRows(self.connection, self.projectId)[0]
        self.assertEqual((various.spentCents, various.budgetCents), (125, 125))
        self.assertEqual(loadTicketItems(self.connection, ticketId)[0].materialId, various.identifier)

    def testEmptyProjectDraftOffersOnlyVariousWithoutCreatingMaterial(self):
        ticketId = ensureTicket(self.connection, None)
        view = TicketsView(self.root, self.connection, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("__new", "project")
            view.editor.set("Roof")
            self.assertTrue(view.finishItemEdit())
            view.startItemEdit("__new", "material")
            self.assertEqual(tuple(view.editor.cget("values")), ("Varios",))
            self.assertEqual(view.editor.get(), "Varios")
            view.editor.event_generate("<KeyRelease>", keysym="a")
            self.assertEqual(tuple(view.editor.cget("values")), ("Varios",))
            self.assertTrue(view.finishItemEdit())
        self.assertEqual(materialRows(self.connection, self.projectId), [])
        self.assertEqual(loadTicketItems(self.connection, ticketId), [])

    def testDraftVariousSelectionStaysAssignedWhenMaterialsAreAdded(self):
        ticketId = ensureTicket(self.connection, None)
        saveProduct(self.connection, "Paint", "units", "2")
        view = TicketsView(self.root, self.connection, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("__new", "project")
            view.editor.set("Roof")
            self.assertTrue(view.finishItemEdit())
            view.startItemEdit("__new", "material")
            view.editor.set("Varios")
            self.assertTrue(view.finishItemEdit())
            view.startItemEdit("__new", "product")
            view.editor.set("Paint")
            self.assertTrue(view.finishItemEdit())
        various = materialRows(self.connection, self.projectId)[0]
        self.assertEqual(loadTicketItems(self.connection, ticketId)[0].materialId, various.identifier)
        saveMaterial(self.connection, self.projectId, "Tiles")
        rows = {material.name: material.spentCents for material in materialRows(self.connection, self.projectId)}
        self.assertEqual(rows, {"Varios": 200, "Tiles": 0})

    def testMaterialSplitRemainsAvailableWithProjectMaterials(self):
        saveMaterial(self.connection, self.projectId, "Tiles")
        saveMaterial(self.connection, self.projectId, "Varios")
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [
            Item("Paint", projectId=self.projectId, ticketId=ticketId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("0", "material")
            self.assertEqual(tuple(view.editor.cget("values")), ("Split", "Tiles", "Varios"))
            self.assertEqual(view.editor.get(), "Split")
            view.cancelItemEdit()

    def testTicketNewRowInheritsPreviousItemOnlyAfterProductSelection(self):
        materialId = saveMaterial(self.connection, self.projectId, "Tiles")
        productId = saveProduct(self.connection, "Paint", "litres", "4", "Other supplier")
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [
            Item("Earlier", "units", 100, "1", supplier="Different", ticketId=ticketId),
            Item("Original", "units", 100, "3", projectId=self.projectId,
                 materialId=materialId, supplier="Builder", ticketId=ticketId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        self.assertFalse(any(view.table.item("__new", "values")))
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("__new", "product")
        view.editor.set("Paint")
        self.assertTrue(view.finishItemEdit())
        self.assertFalse(any(view.table.item("__new", "values")))
        item = loadTicketItems(self.connection, ticketId)[-1]
        self.assertEqual(
            (item.productId, item.ticketId, item.supplier, item.units,
             item.projectId, item.materialId, item.magnitude),
            (productId, ticketId, "Builder", "1", self.projectId, materialId, "litres"))
        self.assertEqual(loadTicketItems(self.connection, ticketId)[0].supplier, "Different")
        view.refresh()
        self.assertFalse(any(view.table.item("__new", "values")))
        self.assertEqual(view.items[-1].materialId, materialId)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("2", "material")
        view.editor.set("Split")
        self.assertTrue(view.finishItemEdit())
        self.assertIsNone(loadTicketItems(self.connection, ticketId)[-1].materialId)
        self.assertFalse(any(view.table.item("__new", "values")))

    def testTicketNewRowKeepsPreviousTicketButNotSplitInMultipleTicketScope(self):
        budgetPatch = patch("showTickets.confirmTicketBudget", return_value=True)
        budgetPatch.start()
        self.addCleanup(budgetPatch.stop)
        productId = saveProduct(self.connection, "Paint", "litres", "4", "Other")
        materialId = saveMaterial(self.connection, self.projectId, "Paint", productId=productId)
        ticketIds = []
        for description in ("First", "Second"):
            movementId = self.connection.execute(
                "INSERT INTO movements (date, type, description, cents) "
                "VALUES ('2026-12-03', 'Gasto', ?, -100000)", (description,)).lastrowid
            ticketIds.append(ensureTicket(self.connection, movementId))
        saveTicketItems(self.connection, ticketIds[1], [
            Item("Original", projectId=self.projectId, supplier="Builder",
                 ticketId=ticketIds[1])])
        view = TicketsView(self.root, self.connection, lambda: None)
        view.showAllMovementTickets()
        self.assertFalse(any(view.table.item("__new", "values")))
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("__new", "product")
        view.editor.set("Paint")
        self.assertTrue(view.finishItemEdit())
        item = loadTicketItems(self.connection, ticketIds[1])[-1]
        self.assertEqual((item.ticketId, item.materialId, item.supplier),
                         (ticketIds[1], materialId, "Builder"))
        view.refresh()
        self.assertEqual(view.items[-1].materialId, materialId)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)):
            view.startItemEdit(str(len(view.items) - 1), "units")
        self.setEditorText(view, "2")
        self.assertTrue(view.finishItemEdit())
        self.assertEqual(loadTicketItems(self.connection, ticketIds[1])[-1].materialId, materialId)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("__new", "ticket")
            view.editor.set(view.ticketDisplayName(ticketIds[0]))
            self.assertTrue(view.finishItemEdit())
            view.startItemEdit("__new", "product")
        view.editor.set("Paint")
        self.assertTrue(view.finishItemEdit())
        self.assertEqual(loadTicketItems(self.connection, ticketIds[0])[-1].ticketId, ticketIds[0])

    def testTicketProductSearchAllowsTypingNewProductThroughPopup(self):
        saveProduct(self.connection, "Tile", "units", "10")
        ensureTicket(self.connection, None)
        view = TicketsView(self.root, self.connection, lambda: None)
        view.pack(fill="both", expand=True)
        self.root.deiconify()
        self.root.update()
        self.root.focus_force()
        view.startItemEdit("__new", "product")
        self.root.update()
        editor = view.editor
        popup = editor.tk.call("ttk::combobox::PopdownWindow", editor)
        self.assertEqual(editor.tk.call("wm", "state", popup), "normal")
        def confirmCreation(*args, **kwargs):
            self.assertEqual(editor.tk.call("wm", "state", popup), "withdrawn")
            self.assertEqual(self.root.tk.call("grab", "current"), "")
            return True
        with patch("showTickets.showNewProductDecision", side_effect=confirmCreation) as confirm:
            for character in "New product":
                focus = self.root.tk.call("focus")
                keysym = "space" if character == " " else character
                self.root.tk.call("event", "generate", focus, "<KeyPress>", "-keysym", keysym)
                self.root.tk.call("event", "generate", focus, "<KeyRelease>", "-keysym", keysym)
                self.root.update()
            self.assertEqual(editor.get(), "New product")
            self.assertEqual(tuple(editor.cget("values")), ())
            confirm.assert_not_called()
            focus = self.root.tk.call("focus")
            self.root.tk.call("event", "generate", focus, "<KeyPress>", "-keysym", "Return")
            self.root.update()
        confirm.assert_called_once()
        self.assertEqual(view.items[0].concept, "New product")
        self.assertEqual(
            self.connection.execute(
                "SELECT concept FROM products WHERE id = ?", (view.items[0].productId,)).fetchone(),
            ("New product",))

    def testTicketSupplierSearchAllowsTypingAndCreatingSupplier(self):
        saveSupplier(self.connection, "Builder")
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [Item("Loose", ticketId=ticketId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        view.pack(fill="both", expand=True)
        self.root.geometry("1600x300")
        self.root.deiconify()
        self.root.update()
        self.root.focus_force()
        view.startItemEdit("0", "supplier")
        self.root.update()
        editor = view.editor
        popup = editor.tk.call("ttk::combobox::PopdownWindow", editor)
        for character in "New supplier":
            focus = self.root.tk.call("focus")
            keysym = "space" if character == " " else character
            self.root.tk.call("event", "generate", focus, "<KeyPress>", "-keysym", keysym)
            self.root.tk.call("event", "generate", focus, "<KeyRelease>", "-keysym", keysym)
            self.root.update()
        self.assertEqual(editor.get(), "New supplier")
        self.assertEqual(tuple(editor.cget("values")), ())
        def confirmCreation(*args, **kwargs):
            self.assertEqual(editor.tk.call("wm", "state", popup), "withdrawn")
            self.assertEqual(self.root.tk.call("grab", "current"), "")
            return True
        with patch("showTickets.messagebox.askyesno", side_effect=confirmCreation) as confirm:
            editor.event_generate("<Return>")
            self.root.update()
        confirm.assert_called_once()
        self.assertEqual(confirm.call_args.kwargs["icon"], "warning")
        self.assertEqual(confirm.call_args.kwargs["default"], "yes")
        self.assertIn("does not exist", confirm.call_args.args[1])
        self.assertEqual(loadTicketItems(self.connection, ticketId)[0].supplier, "New supplier")
        self.assertIn("New supplier", [
            row[0] for row in self.connection.execute("SELECT name FROM suppliers")])

    def testTicketSupplierRejectingCreationRestoresPreviousValue(self):
        saveSupplier(self.connection, "Builder")
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [
            Item("Loose", supplier="Builder", ticketId=ticketId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("0", "supplier")
        self.setEditorText(view, "Unknown supplier")
        with patch("showTickets.messagebox.askyesno", return_value=False) as confirm:
            self.assertFalse(view.finishItemEdit())
        confirm.assert_called_once()
        self.assertEqual(view.editor.get(), "Builder")
        self.assertEqual(loadTicketItems(self.connection, ticketId)[0].supplier, "Builder")
        self.assertEqual(self.connection.execute(
            "SELECT COUNT(*) FROM suppliers WHERE name = 'Unknown supplier'").fetchone(), (0,))
        view.cancelItemEdit()
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("__new", "supplier")
        self.setEditorText(view, "Unknown supplier")
        with patch("showTickets.messagebox.askyesno", return_value=False):
            self.assertFalse(view.finishItemEdit())
        self.assertEqual(view.editor.get(), "")
        self.assertEqual(view.draftItem.supplier, "")

    def testTicketExistingSupplierDoesNotRequestCreation(self):
        saveSupplier(self.connection, "Builder Store")
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [Item("Loose", ticketId=ticketId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("0", "supplier")
        self.setEditorText(view, "builder   store")
        with patch("showTickets.messagebox.askyesno") as confirm:
            self.assertTrue(view.finishItemEdit())
        confirm.assert_not_called()
        self.assertEqual(loadTicketItems(self.connection, ticketId)[0].supplier, "Builder Store")
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM suppliers").fetchone(), (1,))

    def testTicketSupplierSearchSelectsWithKeyboardAndMouse(self):
        saveSupplier(self.connection, "Builder")
        saveSupplier(self.connection, "Timber")
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [Item("Loose", ticketId=ticketId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        view.pack(fill="both", expand=True)
        self.root.geometry("1600x300")
        self.root.deiconify()
        self.root.update()
        self.root.focus_force()
        with patch("showTickets.messagebox.askyesno") as confirm:
            for text, method, expected in (("tim", "keyboard", "Timber"), ("bui", "mouse", "Builder")):
                view.startItemEdit("0", "supplier")
                self.root.update()
                editor = view.editor
                popup = editor.tk.call("ttk::combobox::PopdownWindow", editor)
                for character in text:
                    focus = self.root.tk.call("focus")
                    self.root.tk.call("event", "generate", focus, "<KeyPress>", "-keysym", character)
                    self.root.tk.call("event", "generate", focus, "<KeyRelease>", "-keysym", character)
                    self.root.update()
                self.assertEqual(editor.get(), text)
                self.assertEqual(tuple(editor.cget("values")), (expected,))
                if method == "keyboard":
                    editor.event_generate("<Down>")
                    self.root.update()
                    focus = self.root.tk.call("focus")
                    self.root.tk.call("event", "generate", focus, "<KeyPress>", "-keysym", "Return")
                else:
                    listbox = f"{popup}.f.l"
                    self.root.tk.call("event", "generate", listbox, "<ButtonPress-1>", "-x", 5, "-y", 5)
                    self.root.tk.call("event", "generate", listbox, "<ButtonRelease-1>", "-x", 5, "-y", 5)
                self.root.update()
                self.assertEqual(loadTicketItems(self.connection, ticketId)[0].supplier, expected)
                self.assertEqual(self.root.tk.call("grab", "current"), "")
        confirm.assert_not_called()

    def testTicketProductSearchSelectsFilteredResultWithKeyboard(self):
        productId = saveProduct(self.connection, "Ceramic tile", "m2", "10")
        saveProduct(self.connection, "Timber", "units", "5")
        ensureTicket(self.connection, None)
        view = TicketsView(self.root, self.connection, lambda: None)
        view.pack(fill="both", expand=True)
        self.root.deiconify()
        self.root.update()
        self.root.focus_force()
        view.startItemEdit("__new", "product")
        self.root.update()
        editor = view.editor
        for character in "tile":
            focus = self.root.tk.call("focus")
            self.root.tk.call("event", "generate", focus, "<KeyPress>", "-keysym", character)
            self.root.tk.call("event", "generate", focus, "<KeyRelease>", "-keysym", character)
            self.root.update()
        self.assertEqual(editor.get(), "tile")
        self.assertEqual(len(editor.cget("values")), 1)
        focus = self.root.tk.call("focus")
        self.root.tk.call("event", "generate", focus, "<KeyPress>", "-keysym", "Down")
        self.root.update()
        focus = self.root.tk.call("focus")
        self.root.tk.call("event", "generate", focus, "<KeyPress>", "-keysym", "Return")
        self.root.update()
        self.assertEqual(view.items[0].productId, productId)
        self.assertEqual((view.items[0].concept, view.items[0].magnitude), ("Ceramic tile", "m2"))

    def testTicketProductSearchRecoversMatchesAndSupportsMouseSelection(self):
        productId = saveProduct(self.connection, "Ceramic tile", "m2", "10")
        ensureTicket(self.connection, None)
        view = TicketsView(self.root, self.connection, lambda: None)
        view.pack(fill="both", expand=True)
        self.root.deiconify()
        self.root.update()
        self.root.focus_force()
        view.startItemEdit("__new", "product")
        self.root.update()
        editor = view.editor
        popup = editor.tk.call("ttk::combobox::PopdownWindow", editor)
        for keysym in ("t", "i", "l", "e", "x", "BackSpace"):
            focus = self.root.tk.call("focus")
            self.root.tk.call("event", "generate", focus, "<KeyPress>", "-keysym", keysym)
            self.root.tk.call("event", "generate", focus, "<KeyRelease>", "-keysym", keysym)
            self.root.update()
            if keysym == "x": self.assertEqual(tuple(editor.cget("values")), ())
        self.assertEqual(editor.get(), "tile")
        self.assertEqual(len(editor.cget("values")), 1)
        listbox = f"{popup}.f.l"
        self.root.tk.call("event", "generate", listbox, "<ButtonPress-1>", "-x", 5, "-y", 5)
        self.root.tk.call("event", "generate", listbox, "<ButtonRelease-1>", "-x", 5, "-y", 5)
        self.root.update()
        self.assertEqual(view.items[0].productId, productId)
        self.assertEqual(self.root.tk.call("grab", "current"), "")

    def testTicketNewProductCanBeKeptWithoutCatalogEntry(self):
        ensureTicket(self.connection, None)
        view = TicketsView(self.root, self.connection, lambda: None)
        view.pack(fill="both", expand=True)
        self.root.geometry("1600x300")
        self.root.deiconify()
        self.root.update()
        self.root.focus_force()
        view.startItemEdit("__new", "product")
        self.root.update()
        editor = view.editor
        popup = editor.tk.call("ttk::combobox::PopdownWindow", editor)
        editor.insert(0, "Other")
        def declineCreation(*args, **kwargs):
            self.assertEqual(editor.tk.call("wm", "state", popup), "withdrawn")
            self.assertEqual(self.root.tk.call("grab", "current"), "")
            return False
        with patch("showTickets.showNewProductDecision", side_effect=declineCreation) as confirm:
            editor.event_generate("<Return>")
            self.root.update()
        confirm.assert_called_once()
        self.assertEqual(view.items[0].concept, "Other")
        self.assertIsNone(view.items[0].productId)
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM products").fetchone(), (0,))
        self.assertEqual(view.editorColumn, "units")

    def testCancelRestoresProductCellAndDestroysEditor(self):
        productId = saveProduct(self.connection, "Tile", "m2", "10")
        view = ProductsView(self.root, self.connection, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showProducts.messagebox.showerror"):
            view.startEdit(str(productId), "unitPrice")
            editor = view.editor
            self.setEditorText(view, "invalid")
            self.assertFalse(view.finishEdit())
            view.cancelEdit()
        self.assertFalse(editor.winfo_exists())
        self.assertEqual(view.table.set(str(productId), "unitPrice"), formatAmount(1000))

    def testCreateDeleteLastRowClosesEditorsAcrossCatalogs(self):
        projects, materials, products, suppliers, _ = self.createViews()
        for view, column, name, tableName in (
                (materials, "material", "Tiles", "project_materials"),
                (products, "concept", "Tile", "products"),
                (suppliers, "supplier", "Builder", "suppliers"),
                (projects, "project", "Kitchen", "projects")):
            with self.subTest(view=type(view).__name__), patch.object(
                    view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                    f"{type(view).__module__}.messagebox.askyesno", return_value=True):
                if isinstance(view, SuppliersView): view.startEdit("__new")
                else: view.startEdit("__new", column)
                self.setEditorText(view, name)
                self.assertTrue(view.finishEdit())
                self.assertEqual(view.table.get_children()[-1], "__new")
                self.assertFalse(any(view.table.item("__new", "values")))
                rows = [item for item in view.table.get_children() if item != "__new"]
                if isinstance(view, SuppliersView): view.startEdit(rows[-1])
                else: view.startEdit(rows[-1], column)
                editor = view.editor
                view.table.selection_set(rows)
                view.deleteSelected()
                self.assertIsNone(view.editor)
                self.assertFalse(editor.winfo_exists())
                self.assertEqual(view.table.get_children(), ("__new",))
                self.assertEqual(
                    self.connection.execute(f"SELECT COUNT(*) FROM {tableName}").fetchone(), (0,))

    def testFilteredCatalogRowsSurviveCreationDeletionAndRefresh(self):
        saveProduct(self.connection, "Hidden", "m2", "10")
        saveSupplier(self.connection, "Hidden")
        for view, column in (
                (ProductsView(self.root, self.connection, lambda: None), "concept"),
                (SuppliersView(self.root, self.connection, lambda: None), "supplier")):
            with self.subTest(view=type(view).__name__), patch.object(
                    view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                    f"{type(view).__module__}.messagebox.askyesno", return_value=True):
                view.tableFilter.text.set("Visible")
                if isinstance(view, SuppliersView): view.startEdit("__new")
                else: view.startEdit("__new", column)
                self.setEditorText(view, "Visible")
                self.assertTrue(view.finishEdit())
                visible = next(item for item in view.table.get_children() if item != "__new")
                view.table.selection_set(visible)
                view.deleteSelected()
                self.assertEqual(view.table.get_children(), ("__new",))
                view.tableFilter.text.set("")
                self.assertEqual(
                    [view.table.set(item, column)
                     for item in view.table.get_children() if item != "__new"], ["Hidden"])
                view.refresh()
                self.assertEqual(len(view.table.get_children()), 2)

    def testRefreshPreservesActiveEditsAcrossTables(self):
        for view, column in zip(
                self.createViews(), ("project", "material", "concept", "supplier", "product")):
            with self.subTest(view=type(view).__name__), patch.object(
                    view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                    "showTickets.openComboboxPopup"):
                if isinstance(view, TicketsView): view.startItemEdit("__new", column)
                elif isinstance(view, SuppliersView): view.startEdit("__new")
                else: view.startEdit("__new", column)
                editor = view.editor
                self.setEditorText(view, "Unfinished")
                view.refresh()
                self.assertIs(view.editor, editor)
                self.assertEqual(editor.get(), "Unfinished")
                if isinstance(view, TicketsView): view.cancelItemEdit()
                else: view.cancelEdit()

    def testFailedTicketSaveRestoresItemsAndCanBeRetried(self):
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [Item("Tile", ticketId=ticketId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)):
            view.startItemEdit("0", "units")
        self.setEditorText(view, "2")
        with patch.object(view, "saveScopeItems", side_effect=sqlite3.OperationalError("Write failed")), patch(
                "showTickets.messagebox.showerror") as error:
            self.assertFalse(view.finishItemEdit())
        error.assert_called_once()
        self.assertEqual(view.items[0].units, "1")
        self.assertEqual(loadTicketItems(self.connection, ticketId)[0].units, "1")
        self.assertEqual(view.editor.get(), "2")
        self.assertTrue(view.finishItemEdit())
        self.assertEqual(loadTicketItems(self.connection, ticketId)[0].units, "2")

    def testEmptyProjectScopeAllowsChoosingExistingTicket(self):
        ticketId = ensureTicket(self.connection, None)
        view = TicketsView(self.root, self.connection, lambda: None)
        view.showProjectTickets(self.projectId)
        self.assertEqual(view.table.get_children(), ("__new",))
        self.assertIn(ticketId, view.ticketChoices().values())
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("__new", "ticket")
        view.editor.set(view.ticketDisplayName(ticketId))
        self.assertTrue(view.finishItemEdit())
        self.assertEqual(view.draftItem.ticketId, ticketId)
        self.assertEqual(
            view.table.set("__new", "ticket"), view.ticketDisplayName(ticketId))

    def testTicketCellSearchesMovementsOutsideCurrentScope(self):
        sourceId = ensureTicket(self.connection, None)
        movementId = self.connection.execute(
            "INSERT INTO movements (date, type, description, cents, account) "
            "VALUES ('2026-12-03', 'Gasto', 'Hardware shop', -5000, 'Card')").lastrowid
        view = TicketsView(self.root, self.connection, lambda: None)
        view.pack(fill="both", expand=True)
        self.root.deiconify()
        self.root.update()
        self.root.focus_force()
        view.startItemEdit("__new", "ticket")
        self.root.update()
        view.editor.set("hardware")
        view.editor.event_generate("<KeyRelease>", keysym="e")
        self.root.update()
        self.assertEqual(view.editor.get(), "hardware")
        choices = view.editor.cget("values")
        self.assertEqual(len(choices), 1)
        self.assertIn("Hardware shop", choices[0])
        view.editor.set(choices[0])
        self.assertTrue(view.finishItemEdit())
        ticketId = self.connection.execute(
            "SELECT id FROM tickets WHERE movementId = ?", (movementId,)).fetchone()[0]
        self.assertNotEqual(sourceId, ticketId)
        self.assertEqual(view.draftItem.ticketId, ticketId)

    def testTicketSearchKeepsMovementResultsNewestFirst(self):
        self.connection.executemany(
            "INSERT INTO movements (date, type, description, cents, account) VALUES (?, 'Gasto', ?, -5000, 'Card')",
            [("2026-01-01", "Ferretería Central"), ("2026-12-03", "Central Ferreteria"),
             ("2026-06-02", "Ferreteria Central")])
        view = TicketsView(self.root, self.connection, lambda: None)
        view.pack(fill="both", expand=True)
        self.root.deiconify()
        self.root.update()
        self.root.focus_force()
        view.startItemEdit("__new", "ticket")
        self.root.update()
        self.assertEqual(view.editor.cget("values")[0], "New ticket...")
        view.editor.set("central ferreteria card gasto")
        view.editor.event_generate("<KeyRelease>", keysym="a")
        self.root.update()
        choices = view.editor.cget("values")
        self.assertEqual([choice[:10] for choice in choices],
                         ["2026-12-03", "2026-06-02", "2026-01-01"])
        view.cancelItemEdit()

    def testTicketPopupSelectsExistingRowsTicket(self):
        for index in range(18):
            ensureTicket(self.connection, None)
        standaloneId = ensureTicket(self.connection, None)
        movementId = self.connection.execute(
            "INSERT INTO movements (date, type, description, cents) "
            "VALUES ('2026-12-03', 'Gasto', 'Hardware shop', -5000)").lastrowid
        linkedId = ensureTicket(self.connection, movementId)
        for ticketId in (standaloneId, linkedId):
            saveTicketItems(self.connection, ticketId, [
                Item("Tile", ticketId=ticketId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        view.showAllMovementTickets()
        view.pack(fill="both", expand=True)
        self.root.geometry("1600x300")
        self.root.deiconify()
        self.root.update()
        for ticketId in (standaloneId, linkedId):
            with self.subTest(ticketId=ticketId):
                row = next(str(index) for index, item in enumerate(view.items)
                           if item.ticketId == ticketId)
                view.startItemEdit(row, "ticket")
                self.root.update()
                editor = view.editor
                expected = next(label for label, choice in view.editorTicketChoices.items()
                                if choice == ("ticket", ticketId))
                self.assertEqual(editor.get(), expected)
                popup = editor.tk.call("ttk::combobox::PopdownWindow", editor)
                listbox = f"{popup}.f.l"
                selected = editor.tk.splitlist(
                    editor.tk.call(listbox, "curselection"))
                self.assertEqual(
                    tuple(map(int, selected)), (editor.current(),))
                self.assertTrue(editor.tk.call(listbox, "bbox", editor.current()))
                view.cancelItemEdit()

    def testTicketPopupSuggestsLastVisibleRowsTicketForBlankDraft(self):
        ticketIds = []
        for description in ("First", "Second"):
            movementId = self.connection.execute(
                "INSERT INTO movements (date, type, description, cents) "
                "VALUES ('2026-12-03', 'Gasto', ?, -5000)", (description,)).lastrowid
            ticketId = ensureTicket(self.connection, movementId)
            ticketIds.append(ticketId)
            saveTicketItems(self.connection, ticketId, [Item(description, ticketId=ticketId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        view.showAllMovementTickets()
        view.tableFilter.setColumnFilter("ticket", {view.ticketDisplayName(ticketIds[0])})
        view.pack(fill="both", expand=True)
        self.root.geometry("1600x300")
        self.root.deiconify()
        self.root.update()
        self.assertEqual(view.table.set("__new", "ticket"), "")
        view.startItemEdit("__new", "ticket")
        self.root.update()
        editor = view.editor
        expected = next(label for label, choice in view.editorTicketChoices.items()
                        if choice == ("ticket", ticketIds[0]))
        self.assertEqual(editor.get(), expected)
        popup = editor.tk.call("ttk::combobox::PopdownWindow", editor)
        listbox = f"{popup}.f.l"
        selected = editor.tk.splitlist(editor.tk.call(listbox, "curselection"))
        self.assertEqual(tuple(map(int, selected)), (editor.current(),))
        self.assertTrue(editor.tk.call(listbox, "bbox", editor.current()))
        self.assertIsNone(view.draftItem.ticketId)
        view.cancelItemEdit()
        self.assertEqual(view.table.set("__new", "ticket"), "")
        view.draftItem.ticketId = ticketIds[1]
        view.renderItems()
        view.startItemEdit("__new", "ticket")
        self.assertEqual(view.editorTicketChoices[view.editor.get()], ("ticket", ticketIds[1]))
        view.cancelItemEdit()
        view.draftItem.ticketId = None
        view.renderItems()
        self.root.focus_force()
        view.startItemEdit("__new", "ticket")
        self.root.update()
        view.editor.event_generate("<Down>")
        self.root.update()
        focus = self.root.tk.call("focus")
        self.root.tk.call("event", "generate", focus, "<KeyPress>", "-keysym", "Return")
        self.root.update()
        self.assertEqual(view.draftItem.ticketId, ticketIds[0])
        self.assertEqual(view.editorColumn, "product")
        view.cancelItemEdit()

    def testTicketPopupNewTicketRequiresConfirmation(self):
        view = TicketsView(self.root, self.connection, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("__new", "ticket")
        view.editor.set("New ticket...")
        with patch("showTickets.messagebox.askyesno", return_value=False) as confirm:
            self.assertFalse(view.finishItemEdit())
        confirm.assert_called_once()
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM tickets").fetchone()[0], 0)
        with patch("showTickets.messagebox.askyesno", return_value=True) as confirm:
            self.assertTrue(view.finishItemEdit())
        confirm.assert_called_once()
        self.assertEqual(self.connection.execute(
            "SELECT name, movementId FROM tickets").fetchone(),
            (f"Ticket #{view.draftItem.ticketId}", None))

    def testTicketPopupNewTicketSelectedWithKeyboard(self):
        view = TicketsView(self.root, self.connection, lambda: None)
        view.pack(fill="both", expand=True)
        self.root.deiconify()
        self.root.update()
        self.root.focus_force()
        view.startItemEdit("__new", "ticket")
        self.root.update()
        view.editor.event_generate("<Down>")
        self.root.update()
        focus = self.root.tk.call("focus")
        with patch("showTickets.messagebox.askyesno", return_value=True) as confirm:
            self.root.tk.call("event", "generate", focus, "<KeyPress>", "-keysym", "Return")
            self.root.update()
        confirm.assert_called_once()
        self.assertEqual(self.connection.execute(
            "SELECT movementId FROM tickets WHERE id = ?", (view.draftItem.ticketId,)).fetchone(), (None,))
        self.assertEqual(view.editorColumn, "product")
        view.cancelItemEdit()

    def testTicketSelectionOpensProductEditor(self):
        movementId = self.connection.execute(
            "INSERT INTO movements (date, type, description, cents) "
            "VALUES ('2026-12-03', 'Gasto', 'Hardware shop', -5000)").lastrowid
        view = TicketsView(self.root, self.connection, lambda: None)
        view.pack(fill="both", expand=True)
        self.root.deiconify()
        self.root.update()
        with patch("showTickets.openComboboxPopup"):
            view.startItemEdit("__new", "ticket")
            choice = next(name for name, value in view.editorTicketChoices.items()
                          if value == ("movement", movementId))
            view.editor.set(choice)
            view.editor.event_generate("<<ComboboxSelected>>")
            self.root.update()
            self.assertEqual((view.editorItem, view.editorColumn), ("__new", "product"))
            self.assertEqual(self.connection.execute(
                "SELECT movementId FROM tickets WHERE id = ?", (view.draftItem.ticketId,)).fetchone(),
                (movementId,))
            view.cancelItemEdit()

    def testTicketMouseSelectionOpensProductEditor(self):
        movementId = self.connection.execute(
            "INSERT INTO movements (date, type, description, cents) "
            "VALUES ('2026-12-03', 'Gasto', 'Hardware shop', -5000)").lastrowid
        view = TicketsView(self.root, self.connection, lambda: None)
        view.pack(fill="both", expand=True)
        self.root.deiconify()
        self.root.update()
        view.startItemEdit("__new", "ticket")
        self.root.update()
        editor = view.editor
        editor.focus_force()
        editor.set("hardware")
        editor.event_generate("<KeyRelease>", keysym="e")
        self.root.update()
        self.assertEqual(len(editor.cget("values")), 1)
        popup = editor.tk.call("ttk::combobox::PopdownWindow", editor)
        listbox = f"{popup}.f.l"
        with patch("showTickets.messagebox.askyesno", return_value=False), patch(
                "showTickets.messagebox.showerror") as error:
            editor.tk.call("event", "generate", listbox, "<ButtonPress-1>", "-x", 5, "-y", 5)
            editor.tk.call("event", "generate", listbox, "<ButtonRelease-1>", "-x", 5, "-y", 5)
            self.root.update()
            error.assert_not_called()
        self.assertEqual((view.editorItem, view.editorColumn), ("__new", "product"))
        self.assertEqual(self.connection.execute(
            "SELECT movementId FROM tickets WHERE id = ?", (view.draftItem.ticketId,)).fetchone(),
            (movementId,))
        view.cancelItemEdit()

    def testTicketSelectionDeclinedKeepsTicketEditor(self):
        view = TicketsView(self.root, self.connection, lambda: None)
        view.pack(fill="both", expand=True)
        self.root.deiconify()
        self.root.update()
        with patch("showTickets.openComboboxPopup"), patch(
                "showTickets.messagebox.askyesno", return_value=False):
            view.startItemEdit("__new", "ticket")
            editor = view.editor
            editor.set("New ticket...")
            editor.event_generate("<<ComboboxSelected>>")
            self.root.update()
            self.assertIs(view.editor, editor)
            self.assertEqual(view.editorColumn, "ticket")
            self.assertIsNone(view.draftItem.ticketId)
            view.cancelItemEdit()

    def testExistingItemTicketSelectionOpensProductEditor(self):
        first = ensureTicket(self.connection, None)
        movementId = self.connection.execute(
            "INSERT INTO movements (date, type, description, cents) "
            "VALUES ('2026-12-03', 'Gasto', 'Hardware shop', -5000)").lastrowid
        saveTicketItems(self.connection, first, [Item("Original", ticketId=first)])
        view = TicketsView(self.root, self.connection, lambda: None)
        view.pack(fill="both", expand=True)
        self.root.deiconify()
        self.root.update()
        with patch("showTickets.openComboboxPopup"):
            view.startItemEdit("0", "ticket")
            choice = next(name for name, value in view.editorTicketChoices.items()
                          if value == ("movement", movementId))
            view.editor.set(choice)
            view.editor.event_generate("<<ComboboxSelected>>")
            self.root.update()
            self.assertEqual((view.editorItem, view.editorColumn), ("0", "product"))
            self.assertEqual(self.connection.execute(
                "SELECT t.movementId FROM movement_items i "
                "JOIN tickets t ON t.id = i.ticketId WHERE i.concept = 'Original'").fetchone(),
                (movementId,))
            view.cancelItemEdit()

    def testTicketCellResolvesExactMovementNameOnEnter(self):
        movementId = self.connection.execute(
            "INSERT INTO movements (date, type, description, cents) "
            "VALUES ('2026-12-03', 'Gasto', 'Hardware shop', -5000)").lastrowid
        view = TicketsView(self.root, self.connection, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("__new", "ticket")
        view.editor.set("hardware shop")
        with patch("showTickets.messagebox.askyesno") as confirm:
            self.assertTrue(view.finishItemEdit(SimpleNamespace(keysym="Return")))
        confirm.assert_not_called()
        self.assertEqual(self.connection.execute(
            "SELECT movementId FROM tickets WHERE id = ?", (view.draftItem.ticketId,)).fetchone(),
            (movementId,))

    def testTicketCellSelectsFilteredMovementWithKeyboard(self):
        movementId = self.connection.execute(
            "INSERT INTO movements (date, type, description, cents) "
            "VALUES ('2026-12-03', 'Gasto', 'Hardware shop', -5000)").lastrowid
        view = TicketsView(self.root, self.connection, lambda: None)
        view.pack(fill="both", expand=True)
        self.root.deiconify()
        self.root.update()
        self.root.focus_force()
        view.startItemEdit("__new", "ticket")
        self.root.update()
        view.editor.set("hardware")
        view.editor.event_generate("<KeyRelease>", keysym="e")
        view.editor.event_generate("<KeyPress>", keysym="Down")
        self.root.update()
        focus = self.root.tk.call("focus")
        self.root.tk.call("event", "generate", focus, "<KeyPress>", "-keysym", "Return")
        self.root.update()
        self.assertEqual(self.connection.execute(
            "SELECT movementId FROM tickets WHERE id = ?", (view.draftItem.ticketId,)).fetchone(),
            (movementId,))

    def testTicketCellRequiresChoiceForDuplicateMovementNames(self):
        self.connection.executemany(
            "INSERT INTO movements (date, type, description, cents) VALUES (?, 'Gasto', 'Shop', -5000)",
            [("2026-12-02",), ("2026-12-03",)])
        view = TicketsView(self.root, self.connection, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("__new", "ticket")
        view.editor.set("Shop")
        with patch("showTickets.messagebox.showerror") as error, patch(
                "showTickets.messagebox.askyesno") as confirm:
            self.assertFalse(view.finishItemEdit(SimpleNamespace(keysym="Return")))
        error.assert_called_once()
        confirm.assert_not_called()
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM tickets").fetchone()[0], 0)

    def testTicketCellCreatesNamedTicketOnlyAfterConfirmation(self):
        view = TicketsView(self.root, self.connection, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("__new", "ticket")
        self.setEditorText(view, "New shop")
        event = SimpleNamespace(keysym="Return")
        with patch("showTickets.messagebox.askyesno", return_value=False):
            self.assertFalse(view.finishItemEdit(event))
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM tickets").fetchone()[0], 0)
        with patch("showTickets.messagebox.askyesno", return_value=True):
            self.assertTrue(view.finishItemEdit(event))
        self.assertEqual(
            self.connection.execute("SELECT name, movementId FROM tickets").fetchall(),
            [("New shop", None)])
        self.assertEqual(view.draftItem.ticketId, self.connection.execute(
            "SELECT id FROM tickets").fetchone()[0])

    def testTicketCellEnterCreatesTicketThenEditsProduct(self):
        view = TicketsView(self.root, self.connection, lambda: None)
        view.pack(fill="both", expand=True)
        self.root.deiconify()
        self.root.update()
        self.root.focus_force()
        view.startItemEdit("__new", "ticket")
        self.root.update()
        view.editor.set("Independent shop")
        with patch("showTickets.messagebox.askyesno", return_value=True) as confirm:
            view.editor.event_generate("<KeyPress>", keysym="Return")
            self.root.update()
        confirm.assert_called_once()
        self.assertEqual(self.connection.execute(
            "SELECT name FROM tickets").fetchone(), ("Independent shop",))
        self.assertEqual(view.editorColumn, "product")
        self.assertEqual(view.draftItem.ticketId, self.connection.execute(
            "SELECT id FROM tickets").fetchone()[0])

    def testTicketCellTabCreatesTicketThenEditsProduct(self):
        view = TicketsView(self.root, self.connection, lambda: None)
        view.pack(fill="both", expand=True)
        self.root.deiconify()
        self.root.update()
        self.root.focus_force()
        view.startItemEdit("__new", "ticket")
        self.root.update()
        view.editor.set("Independent shop")
        with patch("showTickets.messagebox.askyesno", return_value=True) as confirm:
            view.editor.event_generate("<Tab>")
            self.root.update()
        confirm.assert_called_once()
        self.assertEqual(self.connection.execute(
            "SELECT name FROM tickets").fetchone(), ("Independent shop",))
        self.assertEqual(view.editorColumn, "product")
        view.cancelItemEdit()

    def testReassigningItemPreservesOtherTicketItems(self):
        sourceId = ensureTicket(self.connection, None)
        targetId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, sourceId, [Item("Moved", ticketId=sourceId)])
        saveTicketItems(self.connection, targetId, [Item("Existing", ticketId=targetId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        view.currentTicket = view.tickets[sourceId]
        view.refresh()
        itemId = view.items[0].identifier
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("0", "ticket")
        view.editor.set(view.ticketDisplayName(targetId))
        self.assertTrue(view.finishItemEdit())
        self.assertEqual(loadTicketItems(self.connection, sourceId), [])
        targetItems = loadTicketItems(self.connection, targetId)
        self.assertEqual({item.concept for item in targetItems}, {"Moved", "Existing"})
        self.assertEqual(next(item.identifier for item in targetItems if item.concept == "Moved"), itemId)

    def testDraftItemPreservesItemsOfTicketOutsideScope(self):
        sourceId = ensureTicket(self.connection, None)
        targetId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, targetId, [Item("Existing", ticketId=targetId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        view.currentTicket = view.tickets[sourceId]
        view.refresh()
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("__new", "ticket")
            view.editor.set(view.ticketDisplayName(targetId))
            self.assertTrue(view.finishItemEdit())
            view.startItemEdit("__new", "product")
        view.editor.set("New item")
        with patch("showTickets.showNewProductDecision", return_value=False):
            self.assertTrue(view.finishItemEdit())
        self.assertEqual(
            {item.concept for item in loadTicketItems(self.connection, targetId)},
            {"Existing", "New item"})

    def testMovingItemToMovementAccountsForExistingItems(self):
        sourceId = ensureTicket(self.connection, None)
        movementId = self.connection.execute(
            "INSERT INTO movements (date, type, description, cents) "
            "VALUES ('2026-12-03', 'Gasto', 'Shop', -1000)").lastrowid
        targetId = ensureTicket(self.connection, movementId)
        saveTicketItems(self.connection, sourceId, [
            Item("Moved", unitPriceCents=600, ticketId=sourceId)])
        saveTicketItems(self.connection, targetId, [
            Item("Existing", unitPriceCents=800, ticketId=targetId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        view.currentTicket = view.tickets[sourceId]
        view.refresh()
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"):
            view.startItemEdit("0", "ticket")
        view.editor.set(view.ticketDisplayName(targetId))
        with patch("showTickets.showTicketAmountDecision", return_value="adjust") as decision:
            self.assertTrue(view.finishItemEdit())
        decision.assert_called_once()
        targetItems = loadTicketItems(self.connection, targetId)
        self.assertEqual(sum(item.totalCents() for item in targetItems), 1000)
        self.assertEqual({item.concept for item in targetItems}, {"Moved", "Existing"})

    def testUnassignMovementButtonKeepsTicketAndItems(self):
        movementId = self.connection.execute(
            "INSERT INTO movements (date, type, description, cents) "
            "VALUES ('2026-12-03', 'Gasto', 'Shop', -1000)").lastrowid
        ticketId = ensureTicket(self.connection, movementId)
        saveTicketItems(self.connection, ticketId, [Item("Tiles", unitPriceCents=500, ticketId=ticketId)])
        onChange = Mock()
        view = TicketsView(self.root, self.connection, onChange)
        view.showAllMovementTickets()
        view.table.selection_set("0")
        controls = view.ticketPicker.master
        button = next(widget for widget in controls.pack_slaves()
                      if widget.winfo_class() == "TButton" and widget.cget("text") == "Unassign movement")
        button.invoke()
        self.assertIsNone(self.connection.execute(
            "SELECT movementId FROM tickets WHERE id = ?", (ticketId,)).fetchone()[0])
        self.assertEqual(loadTicketItems(self.connection, ticketId)[0].totalCents(), 500)
        self.assertIn("No movement", view.table.set("0", "ticket"))
        self.assertEqual(self.connection.execute("SELECT cents FROM movements WHERE id = ?",
                                                 (movementId,)).fetchone(), (-1000,))
        self.root.update_idletasks()
        onChange.assert_called()
        with patch("showTickets.messagebox.showerror") as error:
            view.table.selection_set("0")
            button.invoke()
        error.assert_called_once()

    def testTicketOverrunOffersAdjustUnassignOrCancel(self):
        for choice in ("adjust", "unassign", "cancel"):
            with self.subTest(choice=choice):
                movementId = self.connection.execute(
                    "INSERT INTO movements (date, type, description, cents) "
                    "VALUES ('2026-12-03', 'Gasto', ?, -1000)", (choice,)).lastrowid
                ticketId = ensureTicket(self.connection, movementId)
                saveTicketItems(self.connection, ticketId, [
                    Item("Tiles", unitPriceCents=500, units="1", ticketId=ticketId)])
                view = TicketsView(self.root, self.connection, lambda: None)
                view.selectTicketRecord(ticketId)
                with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)):
                    view.startItemEdit("0", "units")
                    self.setEditorText(view, "3")
                    with patch("showTickets.showTicketAmountDecision", return_value=choice) as decision:
                        result = view.finishItemEdit()
                decision.assert_called_once()
                self.assertEqual(result, choice != "cancel")
                item = loadTicketItems(self.connection, ticketId)[0]
                self.assertEqual(item.units, {"adjust": "2", "unassign": "3", "cancel": "1"}[choice])
                self.assertEqual(self.connection.execute(
                    "SELECT movementId FROM tickets WHERE id = ?", (ticketId,)).fetchone()[0],
                    None if choice == "unassign" else movementId)
                if choice == "cancel":
                    self.assertIsNotNone(view.editor)
                    view.cancelItemEdit()
                if choice == "unassign":
                    self.assertIn("No movement", view.ticketChoice.get())
                    self.assertIn("No movement", view.table.set("0", "ticket"))
                    with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                            "showTickets.showTicketAmountDecision") as noDecision:
                        view.startItemEdit("0", "units")
                        self.setEditorText(view, "10")
                        self.assertTrue(view.finishItemEdit())
                    noDecision.assert_not_called()
                    self.assertEqual(loadTicketItems(self.connection, ticketId)[0].units, "10")
                view.destroy()

    def testOverrunUnassignmentIsAtomicWhenItemSaveFails(self):
        movementId = self.connection.execute(
            "INSERT INTO movements (date, type, description, cents) "
            "VALUES ('2026-12-03', 'Gasto', 'Shop', -1000)").lastrowid
        ticketId = ensureTicket(self.connection, movementId)
        saveTicketItems(self.connection, ticketId, [Item("Tiles", unitPriceCents=500, ticketId=ticketId)])
        self.connection.execute(
            "CREATE TRIGGER reject_item_update BEFORE UPDATE ON movement_items "
            "BEGIN SELECT RAISE(ABORT, 'Save failed'); END")
        view = TicketsView(self.root, self.connection, lambda: None)
        view.selectTicketRecord(ticketId)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.showTicketAmountDecision", return_value="unassign"), patch(
                "showTickets.messagebox.showerror") as error:
            view.startItemEdit("0", "units")
            self.setEditorText(view, "3")
            self.assertFalse(view.finishItemEdit())
        error.assert_called_once()
        self.assertEqual(self.connection.execute(
            "SELECT movementId FROM tickets WHERE id = ?", (ticketId,)).fetchone(), (movementId,))
        self.assertEqual(loadTicketItems(self.connection, ticketId)[0].units, "1")
        view.cancelItemEdit()

    def testOverrunDialogDisplaysAndReturnsEachChoice(self):
        for label, expected in (("Adjust quantity", "adjust"),
                                ("Unassign movement", "unassign"), ("Cancel", "cancel")):
            with self.subTest(choice=label):
                observed = []
                def choose():
                    windows = [window for window in self.root.winfo_children()
                               if isinstance(window, tk.Toplevel)
                               and window.title() == "Ticket exceeds movement"]
                    if not windows: return
                    widgets = [child for frame in windows[0].winfo_children()
                               for child in frame.winfo_children()]
                    buttons = [button for frame in widgets if isinstance(frame, ttk.Frame)
                               for button in frame.winfo_children() if isinstance(button, ttk.Button)]
                    observed.extend(button.cget("text") for button in buttons)
                    next(button for button in buttons if button.cget("text") == label).invoke()
                self.root.after(50, choose)
                self.assertEqual(showTicketAmountDecision(self.root, "Tiles", 1500, 1000, "2"), expected)
                self.assertEqual(observed, ["Adjust quantity", "Unassign movement", "Cancel"])

    def testOverrunUnassignMovesItemWithoutChangingSourceTicket(self):
        source = ensureTicket(self.connection, None)
        movementId = self.connection.execute(
            "INSERT INTO movements (date, type, description, cents) "
            "VALUES ('2026-12-03', 'Gasto', 'Shop', -1000)").lastrowid
        target = ensureTicket(self.connection, movementId)
        saveTicketItems(self.connection, source, [Item("Moved", unitPriceCents=600, ticketId=source)])
        saveTicketItems(self.connection, target, [Item("Existing", unitPriceCents=800, ticketId=target)])
        view = TicketsView(self.root, self.connection, lambda: None)
        view.selectTicketRecord(source)
        itemId = view.items[0].identifier
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"), patch(
                "showTickets.showTicketAmountDecision", return_value="unassign"):
            view.startItemEdit("0", "ticket")
            view.editor.set(view.ticketDisplayName(target))
            self.assertTrue(view.finishItemEdit())
        self.assertEqual(loadTicketItems(self.connection, source), [])
        targetItems = loadTicketItems(self.connection, target)
        self.assertEqual(sum(item.totalCents() for item in targetItems), 1400)
        self.assertEqual(next(item.identifier for item in targetItems if item.concept == "Moved"), itemId)
        self.assertIsNone(self.connection.execute(
            "SELECT movementId FROM tickets WHERE id = ?", (target,)).fetchone()[0])

    def testOverrunUnassignSavesNewDraftItem(self):
        movementId = self.connection.execute(
            "INSERT INTO movements (date, type, description, cents) "
            "VALUES ('2026-12-03', 'Gasto', 'Shop', -1000)").lastrowid
        ticketId = ensureTicket(self.connection, movementId)
        saveTicketItems(self.connection, ticketId, [Item("Existing", unitPriceCents=900, ticketId=ticketId)])
        saveProduct(self.connection, "New", "units", "2")
        view = TicketsView(self.root, self.connection, lambda: None)
        view.selectTicketRecord(ticketId)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.openComboboxPopup"), patch(
                "showTickets.showTicketAmountDecision", return_value="unassign"), patch(
                "showTickets.confirmTicketBudget", return_value=True):
            view.startItemEdit("__new", "product")
            view.editor.set("New")
            self.assertTrue(view.finishItemEdit())
        self.assertEqual([item.concept for item in loadTicketItems(self.connection, ticketId)],
                         ["Existing", "New"])
        self.assertEqual(view.lastTableEditItem, "1")
        self.assertIsNone(self.connection.execute(
            "SELECT movementId FROM tickets WHERE id = ?", (ticketId,)).fetchone()[0])

    def testOverrunUnassignIsNotSavedWhenBudgetDeclined(self):
        movementId = self.connection.execute(
            "INSERT INTO movements (date, type, description, cents) "
            "VALUES ('2026-12-03', 'Gasto', 'Shop', -1000)").lastrowid
        ticketId = ensureTicket(self.connection, movementId)
        saveTicketItems(self.connection, ticketId, [Item("Tiles", unitPriceCents=500, ticketId=ticketId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        view.selectTicketRecord(ticketId)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                "showTickets.showTicketAmountDecision", return_value="unassign"), patch(
                "showTickets.confirmTicketBudget", return_value=False):
            view.startItemEdit("0", "units")
            self.setEditorText(view, "3")
            self.assertFalse(view.finishItemEdit())
        self.assertEqual(self.connection.execute(
            "SELECT movementId FROM tickets WHERE id = ?", (ticketId,)).fetchone(), (movementId,))
        self.assertEqual(loadTicketItems(self.connection, ticketId)[0].units, "1")
        view.cancelItemEdit()

    def testPendingEditorFocusIsCancelledOnEscape(self):
        view = ProductsView(self.root, self.connection, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)):
            view.startEdit("__new", "supplier")
        view.editor.event_generate("<FocusOut>")
        schedule = view.tableFocusSchedule
        self.assertIsNotNone(schedule)
        view.cancelEdit()
        self.assertIsNone(view.tableFocusSchedule)
        self.assertNotIn(schedule, self.root.tk.call("after", "info"))
        self.root.update_idletasks()
        self.assertEqual(view.table.get_children(), ("__new",))

    def testValidationDialogCannotQueueAnotherCommit(self):
        productId = saveProduct(self.connection, "Tile", "m2", "10")
        view = ProductsView(self.root, self.connection, lambda: None)
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)):
            view.startEdit(str(productId), "magnitude")
        self.setEditorText(view, "pieces")
        with patch("showProducts.saveProduct", side_effect=sqlite3.OperationalError("Write failed")), patch(
                "showProducts.messagebox.showerror",
                side_effect=lambda *args, **kwargs: view.editor.event_generate("<FocusOut>")) as error:
            self.assertFalse(view.finishEdit())
        error.assert_called_once()
        self.assertIsNone(getattr(view, "tableFocusSchedule", None))
        view.cancelEdit()

    def testClosingMovementChooserCancelsPendingDialogFocus(self):
        view = TicketsView(self.root, self.connection, lambda: None)
        pending = set(self.root.tk.call("after", "info"))
        window, _ = view.openMovementTicketChooser()
        scheduled = set(self.root.tk.call("after", "info")) - pending
        self.assertTrue(scheduled)
        window.destroy()
        self.assertFalse(scheduled.intersection(self.root.tk.call("after", "info")))

    def testAssignMovementHighlightsAmountsBelowTicketTotal(self):
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [Item("Tiles", unitPriceCents=1000, units="2", ticketId=ticketId)])
        movementIds = [
            self.connection.execute(
                "INSERT INTO movements (date, type, description, cents) VALUES ('2026-12-03', 'Gasto', ?, ?)",
                (name, cents)).lastrowid
            for name, cents in (("Less", -1999), ("Equal", -2000), ("More", 2001), ("Zero", 0))]
        assignedId = ensureTicket(self.connection, movementIds[0])
        saveTicketItems(self.connection, assignedId, [Item("Other", unitPriceCents=1999, ticketId=assignedId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        window, table = view.openMovementTicketChooser(ticketId)
        self.addCleanup(window.destroy)
        self.assertEqual(tuple(table.item(str(movementIds[0]), "tags")), ("movementOver",))
        self.assertEqual(tuple(table.item(str(movementIds[1]), "tags")), ())
        self.assertEqual(tuple(table.item(str(movementIds[2]), "tags")), ())
        self.assertEqual(tuple(table.item(str(movementIds[3]), "tags")), ("movementOver",))
        self.assertEqual(str(table.tag_configure("movementOver", "foreground")), "#b42318")

    def testAssignMovementOnlyOffersExpenses(self):
        ticketId = ensureTicket(self.connection, None)
        identifiers = {}
        for movementType, cents in (("Gasto", -100), ("Expense", 200), ("Ingreso", -300),
                                    ("Income", 400), ("Savings", -500)):
            identifiers[movementType] = self.connection.execute(
                "INSERT INTO movements (date, type, description, cents) VALUES (?, ?, ?, ?)",
                ("2026-12-03", movementType, movementType, cents)).lastrowid
        view = TicketsView(self.root, self.connection, lambda: None)
        window, table = view.openMovementTicketChooser(ticketId)
        self.addCleanup(window.destroy)
        self.assertEqual(set(table.get_children()), {
            str(identifiers["Gasto"]), str(identifiers["Expense"])})
        table.selection_set(str(identifiers["Gasto"]))
        self.assertEqual(view.addSelectedMovementTicket(table, window, ticketId), ticketId)
        self.assertEqual(self.connection.execute(
            "SELECT movementId FROM tickets WHERE id = ?", (ticketId,)).fetchone(),
            (identifiers["Gasto"],))
        chooser, allTable = view.openMovementTicketChooser()
        self.addCleanup(chooser.destroy)
        self.assertEqual(set(allTable.get_children()), {str(identifier) for identifier in identifiers.values()})

    def testAssignMovementShowsSelectedTicketAboveMovements(self):
        first = ensureTicket(self.connection, None)
        second = ensureTicket(self.connection, None)
        saveTicket(self.connection, first, "First ticket")
        saveTicket(self.connection, second, "Roof supplies")
        view = TicketsView(self.root, self.connection, lambda: None)
        view.showAllMovementTickets()
        view.table.selection_set(f"ticket:{second}")
        window, table = view.assignCurrentTicketMovement()
        self.addCleanup(window.destroy)
        frame = table.master.master
        labels = [child.cget("text") for child in frame.winfo_children()
                  if isinstance(child, ttk.Label)]
        self.assertIn(f"Ticket: Roof supplies (ID {second})", labels)

    def testAssignMovementReportsDeletedTicket(self):
        ticketId = ensureTicket(self.connection, None)
        view = TicketsView(self.root, self.connection, lambda: None)
        self.connection.execute("DELETE FROM tickets WHERE id = ?", (ticketId,))
        self.connection.commit()
        with patch("showTickets.messagebox.showerror") as error:
            self.assertIsNone(view.openMovementTicketChooser(ticketId))
        self.assertIn("no longer exists", error.call_args.args[1])

    def testAssignMovementWithEmptyTicketDoesNotHighlightZeroAmount(self):
        ticketId = ensureTicket(self.connection, None)
        movementId = self.connection.execute(
            "INSERT INTO movements (date, type, description, cents) VALUES ('2026-12-03', 'Gasto', 'Zero', 0)").lastrowid
        view = TicketsView(self.root, self.connection, lambda: None)
        window, table = view.openMovementTicketChooser(ticketId)
        self.addCleanup(window.destroy)
        self.assertEqual(tuple(table.item(str(movementId), "tags")), ())

    def testChooseMovementKeepsExistingTicketAmountColors(self):
        movementId = self.connection.execute(
            "INSERT INTO movements (date, type, description, cents) VALUES ('2026-12-03', 'Gasto', 'Shop', -1000)").lastrowid
        ticketId = ensureTicket(self.connection, movementId)
        saveTicketItems(self.connection, ticketId, [Item("Tiles", unitPriceCents=1000, ticketId=ticketId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        window, table = view.openMovementTicketChooser()
        self.addCleanup(window.destroy)
        self.assertEqual(tuple(table.item(str(movementId), "tags")), ("movementExact",))
        self.root.update_idletasks()

    def testCancellingDraftCellKeepsEarlierAcceptedFields(self):
        products = ProductsView(self.root, self.connection, lambda: None)
        tickets = TicketsView(self.root, self.connection, lambda: None)
        for view, firstColumn, nameColumn in (
                (products, "magnitude", "concept"),
                (tickets, "units", "product")):
            with self.subTest(view=type(view).__name__), patch.object(
                    view.table, "bbox", return_value=(0, 0, 180, 22)), patch(
                    "showTickets.openComboboxPopup"):
                if isinstance(view, TicketsView): view.startItemEdit("__new", firstColumn)
                else: view.startEdit("__new", firstColumn)
                self.setEditorText(view, "2" if isinstance(view, TicketsView) else "m2")
                if isinstance(view, TicketsView):
                    self.assertTrue(view.finishItemEdit())
                    view.startItemEdit("__new", nameColumn)
                    view.cancelItemEdit()
                    self.assertEqual(view.draftItem.units, "2")
                else:
                    self.assertTrue(view.finishEdit())
                    view.startEdit("__new", nameColumn)
                    view.cancelEdit()
                    self.assertEqual(view.table.set("__new", "magnitude"), "m2")
                self.assertEqual(
                    self.connection.execute("SELECT COUNT(*) FROM tickets").fetchone(), (0,))

    def testFailedTicketDeletionKeepsItemsAndDraft(self):
        ticketId = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, ticketId, [Item("Tile", ticketId=ticketId)])
        view = TicketsView(self.root, self.connection, lambda: None)
        view.table.selection_set("0")
        with patch("showTickets.messagebox.askyesno", return_value=True), patch(
                "showTickets.messagebox.showerror") as error, patch.object(
                view, "saveScopeItems", side_effect=sqlite3.OperationalError("Write failed")):
            view.deleteItems()
        error.assert_called_once()
        self.assertEqual([item.concept for item in view.items], ["Tile"])
        self.assertEqual(view.table.get_children(), ("0", "__new"))
        self.assertEqual(
            [item.concept for item in loadTicketItems(self.connection, ticketId)], ["Tile"])


if __name__ == "__main__":
    unittest.main()
