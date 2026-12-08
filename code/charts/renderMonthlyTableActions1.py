import tkinter as tk
from datetime import date
from tkinter import font, messagebox, ttk
from cardRefund import isCardRefund
from createChartControls import createTabToolbar
from drawChartLegend import drawChartLegend
from formatAmount import formatAmount
from filterTable import TableFilter, stripeRows
from highlightBudgetCells import BudgetHighlights
from chartTooltip import bindChartTooltip
from monthlyPeriod import movementMonthKey
from showExpenseCategories import (
    SUPERCATEGORIES, SUPER_RATES, categoryLabel, drawMonthCheck,
    selectChartMonth, supercategoryLabel, supercategoryRows)
from renderMonthlyChartActions1 import MonthlyChartActions1Mixin
from renderMonthlyChartActions2 import MonthlyChartActions2Mixin


class MonthlyTotalsTableActions1Mixin:
    def __init__(self, parent, onCategoryMovements=None, onAllMonths=None, onGrouping=None):
        super().__init__(parent, padding=4)
        self.initializeMonthlyTable(onCategoryMovements, onGrouping)
        options = self.buildMonthlyTableControls(onAllMonths)
        self.buildMonthlyTables(options, onAllMonths)

    def initializeMonthlyTable(self, onCategoryMovements, onGrouping):
        self.rows = []
        self.categoryRows = {}
        self.categories = []
        self.error = None
        self.categoryError = None
        self.disabledSummaryKinds = set()
        self.onCategoryMovements = onCategoryMovements
        self.rowKinds = {}
        self.summaryRowKinds = {}
        self.categoryRowIds = set()
        self.columnKinds = {}
        self.monthDescending = True
        self.onGrouping = onGrouping
        self.groupCount = 1
        self.groupCountText = tk.StringVar(value="1")
        self.groupUnit = tk.StringVar(value="Months")
        self.appliedGroupUnit = "Months"
        self.groupRanges = {}
        self.budgetLimits = {}
        self.categoryTypes = {}
        self.categoryMerges = {}
        self.fullMonthIncome = {}
        self.showCategories = tk.BooleanVar(value=True)

    def buildMonthlyTableControls(self, onAllMonths):
        if onAllMonths is not None:
            options = createTabToolbar(self)
            self.tabControls = options
        else:
            options = ttk.Frame(self)
            options.pack(anchor="w")
        if onAllMonths is not None:
            self.allMonthsButton = ttk.Button(options, text="All", command=onAllMonths)
            self.allMonthsButton.pack(side="left")
        self.selectAllButton = ttk.Button(
            options, text="Select all", command=self.selectAll)
        self.selectAllButton.pack(side="left", padx=(4, 0) if onAllMonths is not None else 0)
        if onAllMonths is not None:
            ttk.Label(options, text="Group every").pack(side="left", padx=(12, 4))
            self.groupCountEntry = ttk.Entry(options, textvariable=self.groupCountText, width=5)
            self.groupCountEntry.pack(side="left")
            self.groupCountEntry.bind("<Return>", self.applyGrouping)
            self.groupCountEntry.bind("<FocusOut>", self.applyGrouping)
            self.groupUnitChoice = ttk.Combobox(
                options, textvariable=self.groupUnit, values=("Months", "Days"),
                state="readonly", width=7)
            self.groupUnitChoice.pack(side="left", padx=(4, 0))
            self.groupUnitChoice.bind("<<ComboboxSelected>>", self.applyGrouping)
        self.categoriesOption = ttk.Checkbutton(
            options, text="Categories", variable=self.showCategories, command=self.render)
        self.categoriesOption.pack(side="left", padx=(12, 0))
        self.monthsInRows = tk.BooleanVar(value=True)
        self.monthsInRowsOption = ttk.Checkbutton(
            options, text="Periods in rows" if onAllMonths is not None else "Months in rows",
            variable=self.monthsInRows, command=self.render)
        self.monthsInRowsOption.pack(side="left", padx=(12, 0))
        self.periodSummary = tk.StringVar()
        self.message = tk.StringVar()
        self.messageLabel = ttk.Label(self, textvariable=self.message)
        return options

    def buildMonthlyTables(self, options, onAllMonths):
        tableFrame = ttk.Frame(self)
        tableFrame.pack(fill="both", expand=True)
        self.fixedColumn = ttk.Treeview(tableFrame, columns=("fixed",), show="headings", height=6, selectmode="extended")
        self.fixedColumn.column("fixed", width=110, minwidth=75, stretch=False, anchor="w")
        self.fixedColumn.bind("<Button-1>", self.sortFirstColumn)
        self.fixedColumn.bind("<Double-Button-1>", self.filterFirstColumn)
        self.table = ttk.Treeview(tableFrame, columns=("month", "income", "expenses", "profit"), show="headings", height=6, selectmode="extended")
        self.tableFilter = TableFilter(self.table, self.table)
        self.budgetHighlights = BudgetHighlights(self)
        summaryControls = ttk.Frame(options) if onAllMonths is not None else options
        if onAllMonths is not None: summaryControls.pack(side="left")
        self.compactSummaryLabel = self.tableFilter.showCompactSummary(summaryControls)
        self.summarySeparator = ttk.Label(summaryControls, text="|")
        self.emptyMessageLabel = ttk.Label(summaryControls, textvariable=self.message)
        self.periodSummaryLabel = None
        if onAllMonths is not None:
            self.periodSummaryLabel = ttk.Label(summaryControls, textvariable=self.periodSummary)
            self.periodSummaryLabel.pack(side="left", padx=(6, 0))
        self.table.bind("<Double-Button-1>", self.selectCategoryCell, add="+")
        self.tableFilter.controls.pack_forget()
        self.tableFilter.onChange = self.syncFixedColumn
        self.tableFilter.sumAllColumns = True
        self.tableFilter.fixedSelectionTable = self.fixedColumn
        self.rowSelectionAnchor = None
        self.fixedColumn.bind("<Button-1>", self.selectRow, add="+")
        self.table.bind("<<TreeviewSelect>>", self.syncRowSelection, add="+")
        self.fixedColumn.bind("<Alt-Button-1>", lambda event: self.tableFilter.selectAlt(
            event, self.table["columns"][0]))
        vertical = ttk.Scrollbar(tableFrame, orient="vertical", command=self.table.yview)
        horizontal = ttk.Scrollbar(tableFrame, orient="horizontal", command=self.table.xview)
        def scrollVertical(first, last):
            vertical.set(first, last)
            self.fixedColumn.yview_moveto(first)
            self.budgetHighlights.schedule()
        def scrollHorizontal(first, last):
            horizontal.set(first, last)
            self.budgetHighlights.schedule()
        self.table.configure(yscrollcommand=scrollVertical, xscrollcommand=scrollHorizontal)
        self.fixedColumn.bind("<MouseWheel>", lambda event: (self.table.yview_scroll(-int(event.delta / 120), "units"), "break")[1])
        self.fixedColumn.bind("<Button-4>", lambda event: (self.table.yview_scroll(-1, "units"), "break")[1])
        self.fixedColumn.bind("<Button-5>", lambda event: (self.table.yview_scroll(1, "units"), "break")[1])
        self.fixedColumn.grid(row=0, column=0, sticky="ns")
        self.table.grid(row=0, column=1, sticky="nsew")
        vertical.grid(row=0, column=2, sticky="ns")
        horizontal.grid(row=1, column=1, sticky="ew")
        tableFrame.columnconfigure(1, weight=1)
        tableFrame.rowconfigure(0, weight=1)

    def selectAll(self):
        self.table.selection_set(self.table.get_children())

    def applyGrouping(self, event=None):
        text = self.groupCountText.get().strip()
        unit = self.groupUnit.get()
        limit = 9999 * 12 if unit == "Months" else date.max.toordinal()
        digits = text.lstrip("0")
        if (not text.isascii() or not text.isdigit() or not digits
                or len(digits) > len(str(limit)) or int(digits) > limit):
            self.groupCountText.set(str(self.groupCount))
            self.groupUnit.set(self.appliedGroupUnit)
            messagebox.showerror("Invalid grouping", f"Enter a whole number between 1 and {limit}.", parent=self)
            return
        if hasattr(self, "saveViewGrouping") and not self.saveViewGrouping(int(text), unit):
            self.groupCountText.set(str(self.groupCount))
            self.groupUnit.set(self.appliedGroupUnit)
            return
        self.groupCount = int(text)
        self.appliedGroupUnit = unit
        self.groupCountText.set(str(self.groupCount))
        if self.onGrouping is not None: self.onGrouping()

    def setDynamicData(
            self, rows, categoryRows, categories, ranges,
            error=None, categoryError=None, budgetLimits=None,
            categoryTypes=None, categoryMerges=None,
            fullMonthIncome=None):
        self.rows = rows
        self.categoryRows = dict(categoryRows)
        self.categories = categories
        self.groupRanges = ranges
        self.budgetLimits = budgetLimits or {}
        self.categoryTypes = categoryTypes or {}
        self.categoryMerges = categoryMerges or {}
        self.fullMonthIncome = fullMonthIncome or {}
        self.error = error
        self.categoryError = categoryError
        income = sum(row[1] for row in rows)
        expenses = sum(row[2] for row in rows)
        self.periodSummary.set(
            f"Total | Income: {formatAmount(income)} | Expenses: {formatAmount(expenses)} "
            f"| Profit: {formatAmount(income - expenses)}" if rows else "")
        self.render()
