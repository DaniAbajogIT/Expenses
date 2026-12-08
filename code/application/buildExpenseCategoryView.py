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
from filterCategoryPopup import bindCategoryPopup



def buildExpenseCategoryTable(self):
    categoryControls = buildCategoryControls(self)
    conceptsListFrame = buildAvailableCategoryTable(self, categoryControls)
    buildCategoryEditors(self)
    bindCategoryTableActions(self, conceptsListFrame)
    bindCategorySummaryActions(self)


def buildCategoryControls(self):
    self.newConcept = tk.StringVar()
    categoryControls = createTabToolbar(self.conceptsFrame)
    self.conceptsFrame.tabControls = categoryControls
    ttk.Button(categoryControls, text="Add Category",
               command=self.addCategory).pack(side="left")
    ttk.Button(categoryControls, text="Add Budget",
               command=self.addBudgetPeriod).pack(side="left", padx=(8, 0))
    ttk.Button(categoryControls, text="Delete Budget",
               command=self.openDeleteBudgetDialog).pack(side="left", padx=(8, 0))
    ttk.Button(
        categoryControls, text="Delete selected",
        command=self.deleteCategory).pack(side="left", padx=(8, 0))
    ttk.Button(
        categoryControls, text="Merge categories",
        command=self.toggleCategoryMerges).pack(
            side="left", padx=(8, 0))
    self.categoryOrderMode = "amount"
    self.showCategoryMerges = False
    self.categoryUserOrder = []
    self.categoryOrderChoice = ttk.Combobox(
        categoryControls, values=("OrderByAmount", "OrderByUser"),
        textvariable=self.expenseCategoryChart.categoryOrderValue, state="readonly", width=16)
    self.categoryOrderChoice.set("OrderByAmount")
    self.categoryOrderChoice.pack(side="left", padx=(12, 0))
    self.categoryOrderChoice.bind("<<ComboboxSelected>>", self.changeCategoryOrder)
    self.expenseCategoryChart.categoryOrderChoice.bind("<<ComboboxSelected>>", self.changeCategoryOrder)
    self.categorySpendingMonths = 3
    self.categorySpendingMonthCount = tk.StringVar(value="3")
    ttk.Label(
        categoryControls, text="Months shown:").pack(
            side="left", padx=(12, 4))
    self.categorySpendingMonthEntry = ttk.Entry(
        categoryControls, textvariable=self.categorySpendingMonthCount,
        width=4)
    self.categorySpendingMonthEntry.pack(side="left")
    self.categorySpendingMonthEntry.bind(
        "<Return>", self.changeCategorySpendingMonthCount)
    self.categorySpendingMonthEntry.bind(
        "<FocusOut>", self.changeCategorySpendingMonthCount)
    self.draggedCategory = None
    self.dragCategoryMoved = False
    return categoryControls


def buildAvailableCategoryTable(self, categoryControls):
    conceptsListFrame = ttk.Frame(self.conceptsFrame)
    conceptsListFrame.pack(fill="both", expand=True)
    self.availableConcepts = ttk.Treeview(
        conceptsListFrame, columns=("name", "type", "merged"),
        show="headings", selectmode="browse")
    self.availableConcepts.heading("name", text="Category")
    self.availableConcepts.heading("type", text="Type")
    self.availableConcepts.heading("merged", text="Merged into")
    self.availableConcepts.column("name", width=240)
    self.availableConcepts.column("type", width=100)
    self.availableConcepts.column("merged", width=240)
    stripeRows(self.availableConcepts)
    self.availableConcepts.tag_configure("newCategory", background="white")
    self.availableConceptsFilter = CategoryTableFilter(
        self.conceptsFrame, self.availableConcepts, self)
    self.availableConceptsFilter.showCompactSummary(categoryControls)
    self.availableConceptsFilter.controls.pack_forget()
    self.availableConceptsFilter.pinnedItems.add("__new")
    return conceptsListFrame

from bindExpenseCategoryEditors import buildCategoryEditors, bindCategoryTableActions, bindCategorySummaryActions
from bindModuleFunctions import bindModuleFunctions
bindModuleFunctions(globals(), ['buildCategoryEditors', 'bindCategoryTableActions', 'bindCategorySummaryActions'])
