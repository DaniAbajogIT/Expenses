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
from initializeExpenseInterface import createTabMarker


def buildExpenseCharts(self):
    mainFrame = ttk.Frame(self.contentWindow, padding=12)
    mainFrame.pack(fill="both", expand=True)
    periodRow = buildPeriodControls(self, mainFrame)
    self.panes = tk.PanedWindow(mainFrame, orient="vertical", sashwidth=7, sashrelief="raised")
    self.panes.pack(fill="both", expand=True)
    buildChartTabs(self)
    self.panes.add(self.monthlyTabs, minsize=155, height=240, stretch="always")


def buildPeriodControls(self, mainFrame):
    periodRow = ttk.Frame(mainFrame)
    periodRow.pack(fill="x", pady=(0, 4))
    periodControls = ttk.Frame(periodRow)
    self.periodControls = periodControls
    periodControls.pack(side="left")
    self.databaseDateRange = tk.StringVar(value="Database: — to — | Months: 0")
    dateRangeLabel = ttk.Label(periodControls, textvariable=self.databaseDateRange)
    dateRangeLabel.pack(side="left", padx=(0, 12))
    self.periodStart = tk.StringVar()
    self.periodEnd = tk.StringVar()
    self.periodMonths = tk.StringVar(value="12")
    self.period = ("", "")
    self.appliedPeriodInputs = ("", "")
    self.appliedPeriodMonths = ""
    ttk.Label(periodControls, text="From:").pack(side="left")
    startEntry = ttk.Entry(periodControls, textvariable=self.periodStart, width=11)
    startEntry.pack(side="left", padx=(4, 8))
    ttk.Label(periodControls, text="To:").pack(side="left")
    endEntry = ttk.Entry(periodControls, textvariable=self.periodEnd, width=11)
    endEntry.pack(side="left", padx=(4, 8))
    for entry in (startEntry, endEntry):
        entry.bind("<Return>", self.applyPeriod)
        entry.bind("<FocusOut>", self.applyPeriod)
    ttk.Label(periodControls, text="Months:").pack(side="left")
    monthsEntry = ttk.Entry(periodControls, textvariable=self.periodMonths, width=4)
    monthsEntry.pack(side="left", padx=(4, 0))
    monthsEntry.bind("<Return>", self.applyRecentMonths)
    monthsEntry.bind("<FocusOut>", self.applyRecentMonths)
    ttk.Button(periodControls, text="All", command=lambda: self.setRecentPeriod(0)).pack(side="left", padx=(6, 0))
    self.summary = tk.StringVar()
    summaryRow = ttk.Frame(periodRow)
    summaryRow.pack(side="left", fill="x", expand=True, padx=(6, 0))
    summaryMetrics = ttk.Frame(summaryRow)
    summaryMetrics.pack(side="left")
    self.summaryLabel = ttk.Label(summaryMetrics)
    self.summaryLabel.pack(side="left")
    self.summaryMetricLabels = {
        key: ttk.Label(summaryMetrics) for key in ("income", "expenses", "profit", "current")
    }
    for label in self.summaryMetricLabels.values(): label.pack(side="left", padx=(8, 0))
    for label in (self.summaryLabel, *self.summaryMetricLabels.values()):
        label.configure(wraplength=0)
    self.periodHeader = PeriodHeader(
        periodRow, periodControls, dateRangeLabel, self.databaseDateRange,
        self.summaryLabel, self.summaryMetricLabels)
    return periodRow


def buildChartTabs(self):
    self.monthlyTabs = ttk.Notebook(self.panes)
    self.chartHeader = ChartHeader(self.monthlyTabs)
    self.projectTabMarker = createTabMarker(
        self.monthlyTabs, "#A267AC")
    self.monthlyTabs.bind(
        "<Button-3>", self.openChartTabMenu, add="+")
    self.monthlyTabs.bind(
        "<Double-Button-1>",
        lambda event: self.changeProjectTabNameAt(
            event, chart=True),
        add="+")
    self.selectedMonths = set()
    self.monthlyChart = MonthlyChart(
        self.monthlyTabs, self.selectMonthlyMonths, self.selectMonthlyMovements,
        self.toggleMonthlyMonth, self.editGeneralChartColor,
        self.selectGeneralLegendMovements, self.toggleGeneralSummaryKind,
        self.openMonthlyChartSplit)
    self.expenseCategoryChart = ExpenseCategoryChart(
        self.monthlyTabs, self.selectMonthlyMonths, self.selectMonthlyCategory,
        self.toggleMonthlyMonth, self.selectMonthMovements,
        self.editLegendCategoryName, self.editLegendCategoryColor,
        self.selectLegendCategoryMovements, self.toggleExpenseCategory,
        self.saveExpenseChartLabels, self.openChartDecomposition,
        self.updateMonthlyDetail, chartHeader=self.chartHeader)
    self.expenseCategoryChart.fixedOrderOption.pack_forget()
    self.projectChart = ProjectChartView(
        self.monthlyTabs, self.connection, self.refresh,
        self.openProjectMaterial, deferRefresh=True, chartHeader=self.chartHeader,
        onOpenTickets=self.openProjectTickets,
        onOpenGroup=lambda identifiers: self.openGroupedProjectTickets(None, identifiers))
    self.expenseCategoryChart.setBarLabels(self.expenseChartLabels)
    self.monthlyChart.setDisabledKinds(self.disabledSummaryKinds)
    self.expenseCategoryChart.disabledCategories = set(self.disabledExpenseCategories)
    generalColors = dict(self.connection.execute(
        "SELECT substr(key, 15), value FROM app_settings WHERE key LIKE 'general_color_%'"))
    self.monthlyChart.setLegendColors(generalColors)
    self.monthlyChart.selectedMonths = self.selectedMonths
    self.expenseCategoryChart.selectedMonths = self.selectedMonths
    self.monthlyChart.dateDescending = self.activeDateDescending
    self.expenseCategoryChart.dateDescending = self.activeDateDescending
    self.monthlyTabs.add(self.monthlyChart, text="General")
    self.monthlyTabs.add(self.expenseCategoryChart, text="Expenses")
    self.monthlyTabs.add(
        self.projectChart, text=self.projectsTabName(),
        image=self.projectTabMarker, compound="left")
    self.catalogTabMarker = createTabMarker(self.monthlyTabs, "#2E86AB")
    self.catalogCharts = {}
    for name in ("Tickets", "Products", "Suppliers"):
        chart = CatalogChartView(
            self.monthlyTabs, self.connection, name,
            getItemIds=(
                lambda: self.ticketsView.getDisplayedItemIds()
            ) if name == "Tickets" else None, chartHeader=self.chartHeader,
            onSelect=self.selectCatalogChartEntry, onOpenItems=self.openCatalogChartItems)
        self.catalogCharts[name] = chart
        self.monthlyTabs.add(
            chart, text=name, image=self.catalogTabMarker, compound="left")
