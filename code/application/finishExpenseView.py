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



def finishExpenseInterface(self):
    self.movements = []
    self.totalAvailable = 0
    buttons = createTabToolbar(self.listFrame, pady=(0, 4), before=self.listTable)
    self.buttons = buttons
    self.listFrame.tabControls = buttons
    self.movementScopeMessage = tk.StringVar(value="All movements")
    self.movementTotal = tk.StringVar(value=" |  Total: 0,00 €")
    ttk.Button(buttons, text="All", command=self.showAllMovements).pack(side="left", padx=(0, 4))
    ttk.Button(buttons, text="Select all", command=self.selectAll).pack(side="left")
    ttk.Button(buttons, text="Delete selected", command=self.deleteMovement).pack(side="left", padx=4)
    ttk.Button(buttons, text="Accept selected", command=self.acceptDuplicates).pack(side="left")
    ttk.Button(buttons, text="Unaccept selected", command=self.rejectDuplicates).pack(side="left", padx=4)
    self.adjustmentValue = tk.StringVar(value="0,00 €")
    self.loadedAdjustment = None
    self.adjustmentConnection = None
    self.movementToggle = ttk.Button(
        buttons, text="New movement...", command=self.toggleMovementForm)
    self.movementToggle.pack(side="left", padx=(8, 0))
    ttk.Label(buttons, textvariable=self.movementScopeMessage).pack(side="left", padx=(8, 0))
    ttk.Label(buttons, textvariable=self.movementTotal).pack(side="left", padx=(8, 0))
    self.movementWindow = None
    self.movementForm = None
    self.movementDate = tk.StringVar(value=date.today().isoformat())
    self.movementType = tk.StringVar(value=movementLabels[movementTypes[1]])
    self.description = tk.StringVar()
    self.amount = tk.StringVar()
    self.databaseLabel = tk.StringVar()
    ttk.Label(self.movementArea, textvariable=self.databaseLabel).pack(side="bottom", anchor="w")
    self.tabs.pack(fill="both", expand=True)
    self.updateDatabaseLabel()
    self.setRecentPeriod(12)
    from projectTickets.reorderProjectTabs import bindProjectTabOrder
    bindProjectTabOrder(self, self.tabs)
    bindProjectTabOrder(self, self.monthlyTabs)
    self.tabs.bind("<<NotebookTabChanged>>", self.changeTab, add="+")
    self.tabs.bind("<Button-1>", self.selectLinkedTab, add="+")
    self.lastChartTab = self.monthlyTabs.select()
    self.monthlyTabs.bind("<<NotebookTabChanged>>", self.changeChartTab, add="+")
    self.monthlyTabs.bind("<Button-1>", self.selectLinkedTab, add="+")
    self.temporaryChangeBaseline = self.connection.total_changes
    self.tableFilter.showCompactSummary(buttons, separator=True)
