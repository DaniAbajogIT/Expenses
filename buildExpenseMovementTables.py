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



def buildMovementTabTables(self):
    self.movementArea = ttk.Frame(self.panes)
    self.panes.add(self.movementArea, minsize=160, height=320, stretch="always")
    self.tabs = ttk.Notebook(self.movementArea)
    self.tabs.bind("<Button-3>", self.openTabMenu, add="+")
    self.tabs.bind(
        "<Double-Button-1>",
        lambda event: self.changeProjectTabNameAt(event),
        add="+")
    self.listFrame = ttk.Frame(self.tabs)
    self.uniqueFrame = ttk.Frame(self.tabs)
    self.conceptsFrame = ttk.Frame(self.tabs)
    self.monthlyFrame = ttk.Frame(self.tabs)
    self.projectsFrame = ttk.Frame(self.tabs)
    self.ticketsFrame = ttk.Frame(self.tabs)
    self.productsFrame = ttk.Frame(self.tabs)
    self.suppliersFrame = ttk.Frame(self.tabs)
    self.selectedMonth = None
    self.movementScopeRange = None
    self.movementScopeMonths = None
    self.movementScopeAllDates = False
    self.monthMovementType = None
    self.monthMovementCategories = None
    self.monthMovementLabel = ""
    self.monthMovementChartLabel = ""
    self.movementScopeActive = False
    self.categoriesFrame = self.conceptsFrame
    self.tabs.add(self.listFrame, text="Movements")
    self.tabs.add(self.monthlyFrame, text="Monthly")
    self.tabs.add(self.conceptsFrame, text="Budgets")
    self.tabs.add(self.uniqueFrame, text="Concepts")
    self.tabs.add(
        self.projectsFrame, text=self.projectsTabName())
    self.tabs.tab(
        self.projectsFrame, image=self.projectTabMarker,
        compound="left")
    self.projectBudgets = ProjectsView(
        self.projectsFrame, self.connection, self.refresh,
        self.openProjectMaterial, self.openProjectTickets,
        deferRefresh=True)
    self.projectsFrame.tabControls = self.projectBudgets.tabControls
    self.projectBudgets.pack(fill="both", expand=True)
    self.tabs.add(self.ticketsFrame, text="Tickets")
    self.tabs.tab(
        self.ticketsFrame, image=self.catalogTabMarker,
        compound="left")
    self.ticketsView = TicketsView(
        self.ticketsFrame, self.connection, self.refresh,
        self.openProjectMaterial, self.openReferenceRecord,
        deferRefresh=True)
    self.ticketsFrame.tabControls = self.ticketsView.tabControls
    self.ticketsView.pack(fill="both", expand=True)
    self.tabs.add(self.productsFrame, text="Products")
    self.tabs.tab(
        self.productsFrame, image=self.catalogTabMarker,
        compound="left")
    self.productsView = ProductsView(
        self.productsFrame, self.connection, self.refresh,
        self.openReferenceRecord, deferRefresh=True)
    self.productsFrame.tabControls = self.productsView.tabControls
    self.productsView.pack(fill="both", expand=True)
    self.tabs.add(self.suppliersFrame, text="Suppliers")
    self.tabs.tab(
        self.suppliersFrame, image=self.catalogTabMarker,
        compound="left")
    self.suppliersView = SuppliersView(
        self.suppliersFrame, self.connection, self.refresh,
        self.openSupplierTickets, deferRefresh=True)
    self.suppliersFrame.tabControls = self.suppliersView.tabControls
    self.suppliersView.pack(fill="both", expand=True)
    self.catalogChartViews = (
        (self.ticketsFrame, self.ticketsView, self.catalogCharts["Tickets"]),
        (self.productsFrame, self.productsView, self.catalogCharts["Products"]),
        (self.suppliersFrame, self.suppliersView, self.catalogCharts["Suppliers"]))
    self.ticketsView.bind(
        "<<TicketItemsChanged>>",
        lambda event: self.catalogCharts["Tickets"].refresh()
        if self.monthlyTabs.select() == str(self.catalogCharts["Tickets"])
        else None)
    def refreshTicketCatalogs(event=None):
        self.productsView.refresh()
        self.suppliersView.refresh()
        self.catalogCharts["Products"].refresh()
        self.catalogCharts["Suppliers"].refresh()
    self.ticketsView.bind(
        "<<TicketCatalogChanged>>", refreshTicketCatalogs, add="+")
    self.monthlyTable = MonthlyTotalsTable(
        self.monthlyFrame, self.selectTableCategoryMovements,
        self.selectAllMonthlyMonths, self.updateMonthlyDetail)
    self.monthlyFrame.tabControls = self.monthlyTable.tabControls
    self.monthlyTable.monthDescending = self.activeDateDescending
    self.monthlyTable.pack(fill="both", expand=True)
    self.monthlyTable.setDisabledSummaryKinds(self.disabledSummaryKinds)
    self.applyTableTabColors()


def buildMainMovementTable(self):
    self.listTable = ttk.Frame(self.listFrame)
    self.table = ttk.Treeview(self.listTable, columns=("date", "type", "description", "category", "account", "amount", "accepted"), show="headings", selectmode="extended")
    self.tableFilter = TableFilter(self.listFrame, self.table)
    self.tableFilter.totalItemCount = \
        lambda: len(getattr(self, "allMovements", ()))
    self.tableFilter.showSelectionSummary()
    self.tableFilter.dateColumn = lambda: "date"
    self.tableFilter.controls.pack_forget()
    self.listTable.pack(fill="both", expand=True)
    for column, title, width in (
        ("date", "Date", 110), ("type", "Type", 150),
        ("description", "Description", 300), ("category", "Category", 120), ("account", "Account", 150), ("amount", "Amount", 130), ("accepted", "Accepted", 80),
    ):
        self.table.heading(column, text=title)
        self.table.column(column, width=width, anchor="e" if column == "amount" else "w")
    self.table.configure(displaycolumns=("date", "type", "description", "category", "amount", "accepted"))
    vertical = ttk.Scrollbar(self.listTable, orient="vertical", command=self.table.yview)
    horizontal = ttk.Scrollbar(self.listTable, orient="horizontal", command=self.table.xview)
    self.table.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
    self.table.grid(row=0, column=0, sticky="nsew")
    vertical.grid(row=0, column=1, sticky="ns")
    horizontal.grid(row=1, column=0, sticky="ew")
    self.listTable.rowconfigure(0, weight=1)
    self.listTable.columnconfigure(0, weight=1)


def buildDuplicateTable(self):
    self.duplicatesWindow = tk.Toplevel(self.contentWindow)
    self.duplicatesWindow.withdraw()
    self.duplicatesWindow.protocol("WM_DELETE_WINDOW", self.closeDuplicates)
    self.duplicatesFrame = ttk.Frame(self.duplicatesWindow, padding=8)
    self.duplicatesFrame.pack(fill="both", expand=True)
    self.duplicatesDatabaseLabel = tk.StringVar()
    ttk.Label(self.duplicatesFrame, textvariable=self.duplicatesDatabaseLabel).pack(anchor="w", pady=(0, 6))
    self.showAccepted = tk.BooleanVar(value=False)
    duplicateControls = createResponsiveToolbar(self.duplicatesFrame)
    ttk.Button(duplicateControls, text="Find all duplicates",
               command=self.findAllDuplicates).pack(side="left", padx=(0, 8))
    self.duplicatesTable = createDuplicateTable(self.duplicatesFrame)
    ttk.Button(duplicateControls, text="Select all",
               command=lambda: self.duplicatesTable.selection_set(
                   self.duplicatesTable.get_children())).pack(
                       side="left", padx=(12, 0))
    ttk.Button(duplicateControls, text="Delete selected",
               command=lambda: self.deleteMovement(self.duplicatesTable)).pack(side="left", padx=4)
    ttk.Button(duplicateControls, text="Accept selected",
               command=lambda: self.acceptDuplicates(self.duplicatesTable)).pack(side="left")
    ttk.Button(duplicateControls, text="Unaccept selected",
               command=lambda: self.rejectDuplicates(self.duplicatesTable)).pack(side="left", padx=4)
    ttk.Checkbutton(duplicateControls, text="Show accepted", variable=self.showAccepted,
                    command=self.refresh).pack(side="left", padx=(8, 0))
    self.duplicatesTable.tableFilter.totalItemCount = \
        lambda: len(getattr(self, "allMovements", ()))
    self.duplicatesTable.tableFilter.showSelectionSummary()
    self.duplicatesTable.tableFilter.showCompactSummary(duplicateControls)
    self.duplicatesTable.tableFilter.controls.pack_forget()
