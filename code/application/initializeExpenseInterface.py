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



def createTabMarker(parent, color):
    marker = tk.PhotoImage(master=parent, width=11, height=11)
    marker.put(color, to=(0, 0, 11, 11))
    return marker


def initializeExpenseApplicationState(self, window, connection, workspace, multiDatabase):
    self.window = window
    self.connection = connection
    self.tabWorkspace = workspace if workspace is not None else self if multiDatabase else None
    self.contentWindow = window
    self.isTemporary = not bool(connection.execute("PRAGMA database_list").fetchone()[2])
    if workspace is None:
        window.title("Expenses and savings")
        window.geometry(f"{min(1200, window.winfo_screenwidth())}x{min(760, window.winfo_screenheight())}")
        window.minsize(720, 440)
        window.protocol("WM_DELETE_WINDOW", self.closeAllDatabases if multiDatabase else self.close)
        if multiDatabase:
            self.databaseTabs = ttk.Notebook(window)
            self.databaseTabs.pack(fill="both", expand=True)
            self.databaseTabs.bind("<<NotebookTabChanged>>", self.activateDatabaseTab)
            self.databaseTabs.bind("<Button-1>", self.startDatabaseTabDrag)
            self.databaseTabs.bind("<B1-Motion>", self.dragDatabaseTab)
            self.databaseTabs.bind("<ButtonRelease-1>", self.finishDatabaseTabDrag)
            self.databaseTabs.bind("<Button-3>", self.showDatabaseTabMenu)
            self.draggedDatabaseTab = None
            self.databaseTabMenu = tk.Menu(window, tearoff=False)
            self.contextDatabaseTab = None
            self.databaseTabMenu.add_command(
                label="Close", command=self.closeContextDatabaseTab)
            self.contentWindow = ttk.Frame(self.databaseTabs)
            self.databaseTabs.add(
                self.contentWindow, text="Untitled (unsaved)")
            self.databaseTabs.select(self.contentWindow)
            self.databaseApplications = {str(self.contentWindow): self}

    descending = True
    self.dateDescending = tk.BooleanVar(value=descending)
    self.activeDateDescending = descending
    self.disabledExpenseCategories = self.readDisabledSetting("disabled_expense_categories")
    self.disabledSummaryKinds = self.readDisabledSetting("disabled_summary_kinds")
    self.expenseChartLabels = self.readJsonSetting("expense_chart_labels", {})
    self.monthStartDay = self.readMonthStartDay()
    self.categoryMerges = {}
    self.categoryColors = {}
    self.categoryNames = []
    colorMode = self.connection.execute(
        "SELECT value FROM app_settings "
        "WHERE key = 'view_color_mode'").fetchone()
    self.colorMode = tk.StringVar(
        value=colorMode[0] if colorMode else "user")
    refundSetting = self.connection.execute(
        "SELECT value FROM app_settings WHERE key = 'card_refunds_offset_expenses'").fetchone()
    self.cardRefundsOffsetExpenses = tk.BooleanVar(
        value=refundSetting is not None and refundSetting[0] == "1")
    visualization = self.readTableVisualization()
    self.tableAlternateRows = tk.BooleanVar(value=visualization["alternateRows"])
    self.tableCategoryText = tk.BooleanVar(value=visualization["categoryText"])
    self.tableCategoryCells = tk.BooleanVar(value=visualization["categoryCells"])
    self.tableBorders = tk.BooleanVar(value=visualization["borders"])
    self.tableAutoFitColumns = tk.StringVar(value=visualization["autoFitColumns"])
    self.applyGeneralFontSize()
    self.configureTableVisualization()
    initializeEditHistory(self)


def buildDatabaseSourceMenu(self, parentMenu):
    sourceMenu = tk.Menu(parentMenu, tearoff=False)
    movementMenu = tk.Menu(sourceMenu, tearoff=False)
    movementMenu.add_command(
        label="From file...",
        command=lambda: self.openDatabaseMerge("file"))
    movementMenu.add_command(
        label="From bank connection...",
        command=self.openBankConnection)
    sourceMenu.add_cascade(
        label="Movements", menu=movementMenu)
    sourceMenu.add_command(
        label="ConceptsCategory",
        command=lambda: self.importCategoryReference(True))
    parentMenu.add_cascade(label="Add", menu=sourceMenu)


def buildSettingsMenu(self, menu):
    settingsMenu = tk.Menu(menu, tearoff=False)
    self.settingsMenu = settingsMenu
    self.settingsMenuPosition = None
    settingsMenu.configure(
        postcommand=self.rememberSettingsMenuPosition)
    settingsMenu.add_radiobutton(
        label="Dates descending", variable=self.dateDescending,
        value=True, command=self.changeDateOrder)
    settingsMenu.add_radiobutton(
        label="Dates ascending", variable=self.dateDescending,
        value=False, command=self.changeDateOrder)
    settingsMenu.add_checkbutton(
        label="Card refunds offset expenses",
        variable=self.cardRefundsOffsetExpenses,
        command=self.changeRefundSetting)
    settingsMenu.add_separator()
    settingsMenu.add_checkbutton(
        label="Alternate row colors", variable=self.tableAlternateRows,
        command=self.changeTableVisualization, state="disabled")
    settingsMenu.add_checkbutton(
        label="Category color in text", variable=self.tableCategoryText,
        command=self.changeTableVisualization)
    settingsMenu.add_checkbutton(
        label="Category color in cell", variable=self.tableCategoryCells,
        command=self.changeTableVisualization)
    settingsMenu.add_checkbutton(
        label="Column borders", variable=self.tableBorders,
        command=self.changeTableVisualization)
    settingsMenu.add_separator()
    for label, value in (
            ("Auto", "auto"), ("On", "on"), ("Off", "off")):
        settingsMenu.add_radiobutton(
            label=f"Auto-adjust columns: {label}",
            variable=self.tableAutoFitColumns, value=value,
            command=self.changeTableVisualization)
    settingsMenu.add_separator()
    settingsMenu.add_command(
        label="Set Balance...", command=self.editBalance)
    settingsMenu.add_command(
        label="Set Month Starting...",
        command=self.editMonthStartDay)
    settingsMenu.add_command(
        label="Set Chart font size...",
        command=self.editGeneralFontSize)
    settingsMenu.add_separator()
    colorsMenu = tk.Menu(settingsMenu, tearoff=False)
    colorsMenu.add_radiobutton(
        label="No colors", variable=self.colorMode,
        value="none", command=lambda: self.changeColorMode("none"))
    colorsMenu.add_radiobutton(
        label="User colors", variable=self.colorMode,
        value="user", command=lambda: self.changeColorMode("user"))
    colorsMenu.add_separator()
    colorsMenu.add_command(
        label="Edit all colors...",
        command=self.editAllColors)
    settingsMenu.add_cascade(label="Colors", menu=colorsMenu)
    menu.add_cascade(label="View", menu=settingsMenu)
