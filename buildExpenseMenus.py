import tkinter as tk
from datetime import date
from tkinter import font, messagebox, ttk
from createChartControls import createTabToolbar
from createChartHeader import ChartHeader
from createResponsiveToolbar import createResponsiveToolbar
from fitPeriodHeader import PeriodHeader
from filterTable import TableFilter, stripeRows
from manageEditHistory import initializeEditHistory, recordEditHistory
from orderCategories import CategoryTableFilter
from saveMovement import movementLabels, movementTypes
from showDuplicates import createDuplicateTable
from showExpenseCategories import ExpenseCategoryChart
from showMonthlySummary import MonthlyChart, MonthlyTotalsTable
from showProjects import ProjectsView
from showProducts import ProductsView
from showTickets import TicketsView
from showSuppliers import SuppliersView
from showProjectCharts import ProjectChartView
from showCatalogCharts import CatalogChartView
from projectTickets.manageTableEditing import bindPopupReturn
from initializeExpenseInterface import buildDatabaseSourceMenu
from initializeExpenseInterface import buildSettingsMenu


def buildExpenseMenu(self, window, workspace):

    menu = tk.Menu(window)
    self.menu = menu
    fileMenu = tk.Menu(menu, tearoff=False)
    clearMenu = tk.Menu(fileMenu, tearoff=False)
    clearMenu.add_command(
        label="Active database", command=self.clearActiveDatabase)
    clearMenu.add_command(
        label="All databases", command=self.clearAllDatabases)
    clearMenu.add_separator()
    clearMenu.add_command(
        label="Projects", command=self.clearProjects)
    fileMenu.add_cascade(label="Clear", menu=clearMenu)
    fileMenu.add_command(label="New", command=self.newFile)
    fileMenu.add_command(label="Open...", command=self.openFile)
    fileMenu.add_command(label="Close", command=self.closeFiles)
    fileMenu.add_separator()
    fileMenu.add_command(label="Save", command=self.saveFile)
    fileMenu.add_command(label="Save all", command=self.saveAllFiles)
    fileMenu.add_command(label="Save As...", command=self.saveFileAs)
    fileMenu.add_separator()
    buildDatabaseSourceMenu(self, fileMenu)
    importMenu = tk.Menu(fileMenu, tearoff=False)
    movementImportMenu = tk.Menu(importMenu, tearoff=False)
    movementImportMenu.add_command(
        label="From file", command=self.openGeneric)
    movementImportMenu.add_command(
        label="From bank connection", command=self.openBankConnection)
    importMenu.add_cascade(
        label="Movements", menu=movementImportMenu)
    importMenu.add_command(
        label="ConceptsCategory",
        command=lambda: self.importCategoryReference(True))
    importMenu.add_command(
        label="ConceptCategoryColor",
        command=self.importCategoryColors)
    fileMenu.add_cascade(label="Import", menu=importMenu)
    exportMenu = tk.Menu(fileMenu, tearoff=False)
    exportMenu.add_command(
        label="Movements", command=self.exportMovementRows)
    exportMenu.add_command(
        label="ConceptsCategory", command=self.openCategoryMappings)
    fileMenu.add_cascade(label="Export", menu=exportMenu)
    menu.add_cascade(label="File", menu=fileMenu)
    editMenu = tk.Menu(
        menu, tearoff=False,
        postcommand=lambda: recordEditHistory(self))
    self.editMenu = editMenu
    editMenu.add_command(
        label="Undo", accelerator="Ctrl+Z", command=self.undoEdit,
        state="disabled")
    editMenu.add_command(
        label="Redo", accelerator="Ctrl+Shift+Z", command=self.redoEdit,
        state="disabled")
    editMenu.add_separator()
    editMenu.add_command(
        label="Concepts Category table...",
        command=self.importCategoryReference)
    menu.add_cascade(label="Edit", menu=editMenu)
    toolMenu = tk.Menu(menu, tearoff=False)
    toolMenu.add_command(label="Merge Database...", command=self.openDatabaseMerge)
    toolMenu.add_command(label="Compare Database...", command=self.openBankComparison)
    toolMenu.add_command(
        label="Compare Database Categories...",
        command=self.openCategoryComparison)
    toolMenu.add_command(
        label="Split Database Movement...", command=self.openMovementDecomposition)
    toolMenu.add_command(
        label="Find Internal Transfers...", command=self.openTransferPairs)
    toolMenu.add_command(
        label="Find duplicates...", command=self.openDuplicates)
    toolMenu.add_command(
        label="Check product consistency...",
        command=self.openProductSanity)
    buildSettingsMenu(self, menu)
    menu.add_cascade(label="Tools", menu=toolMenu)
    if workspace is None:
        window.bind("<Control-z>", bindUndoShortcut(self), add="+")
        window.bind("<Control-Shift-Z>", bindRedoShortcut(self), add="+")
        window.bind("<Control-y>", bindRedoShortcut(self), add="+")
    if workspace is None: window.config(menu=menu)


def bindUndoShortcut(application):
    def undo(event):
        resolveShortcutApplication(application, event).undoEdit()
        return "break"
    return undo


def bindRedoShortcut(application):
    def redo(event):
        resolveShortcutApplication(application, event).redoEdit()
        return "break"
    return redo


def resolveShortcutApplication(application, event):
    workspace = getattr(application, "tabWorkspace", None)
    if hasattr(workspace, "databaseApplications"):
        return workspace.databaseApplications.get(
            workspace.databaseTabs.select(), application)
    detached = getattr(
        event.widget.winfo_toplevel(), "detachedApplication", None)
    return detached or application
