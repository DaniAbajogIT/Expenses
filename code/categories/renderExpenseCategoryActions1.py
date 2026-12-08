import colorsys
import hashlib
import math
import tkinter as tk
from datetime import date
from decimal import Decimal
from fractions import Fraction
from tkinter import font, messagebox, simpledialog, ttk
from createChartControls import createChartControls, readChartPercentage
from drawChartLegend import drawChartLegend
from formatAmount import formatAmount
from formatBudgetDetails import formatBudgetDetails
from parseBankAmount import parseBankAmount
from cardRefund import isCardRefund
from configureToolWindow import configureToolWindow
from monthlyPeriod import movementMonthKey
from manageWidgetCallbacks import clearWidgetAfter
from showExpenseCategories import selectChartMonth


class ExpenseCategoryChartActions1Mixin:
    def __init__(self, parent, onMonthSelected=None, onCategorySelected=None, onMonthToggled=None,
                 onMonthMovements=None, onCategoryNameEdit=None, onCategoryColorEdit=None,
                 onLegendMovements=None, onCategoryToggle=None, onBarLabel=None,
                 onSplitMovements=None, onLegendOrderChange=None, chartHeader=None):
        super().__init__(parent, padding=4)
        self.initializeCategoryChart(onMonthSelected, onCategorySelected,
            onMonthToggled, onMonthMovements, onCategoryNameEdit,
            onCategoryColorEdit, onLegendMovements, onCategoryToggle,
            onBarLabel, onSplitMovements, onLegendOrderChange)
        controlsFrame, legendFrame = self.buildCategoryCanvases()
        self.buildCategoryControls(controlsFrame, legendFrame, chartHeader)
        self.bindCategoryChartActions()

    def initializeCategoryChart(
            self, onMonthSelected, onCategorySelected, onMonthToggled,
            onMonthMovements, onCategoryNameEdit, onCategoryColorEdit,
            onLegendMovements, onCategoryToggle, onBarLabel,
            onSplitMovements, onLegendOrderChange):
        self.rows = []
        self.categories = []
        self.categoryOrder = None
        self.budgetLimits = {}
        self.budgetCategories = []
        self.budgetMonths = []
        self.activeCategories = []
        self.disabledCategories = set()
        self.categoryColors = {}
        self.displayRows = []
        self.displayCategories = []
        self.renderedLegendCategories = []
        self.barDetails = {}
        self.smallCategoryMembers = {}
        self.smallGroupName = "Other (small)"
        self.tooltip = None
        self.error = None
        self.dateDescending = True
        self.labelFonts = []
        self.barLabels = {}
        self.axisMaximumOverride = None
        self.categoryAxisMaximumOverride = None
        self.supercategoryAxisMaximumOverride = None
        self.renderedSupercategoryMode = False
        self.axisRange = None
        self.chartGroupWidth = 0
        self.pendingAxisDraw = None
        self.resetChartScroll = True
        self.onMonthSelected = onMonthSelected
        self.onCategorySelected = onCategorySelected
        self.onMonthToggled = onMonthToggled
        self.onMonthMovements = onMonthMovements
        self.onCategoryNameEdit = onCategoryNameEdit
        self.onCategoryColorEdit = onCategoryColorEdit
        self.onLegendMovements = onLegendMovements
        self.onCategoryToggle = onCategoryToggle
        self.onBarLabel = onBarLabel
        self.onSplitMovements = onSplitMovements
        self.onLegendOrderChange = onLegendOrderChange
        self.selectedMonths = set()

    def buildCategoryCanvases(self):
        controlsFrame = ttk.Frame(self)
        controlsFrame.grid(row=0, column=0, columnspan=4, sticky="ew")
        self.axis = tk.Canvas(self, background="white", highlightthickness=0, width=75, height=140)
        self.chart = tk.Canvas(self, background="white", highlightthickness=0, height=140)
        self.horizontal = ttk.Scrollbar(self, orient="horizontal", command=self.chart.xview)
        self.chart.configure(xscrollcommand=self.updateChartScroll)
        self.axis.grid(row=1, column=0, sticky="ns")
        self.chart.grid(row=1, column=1, sticky="nsew")
        self.horizontal.grid(row=2, column=1, sticky="ew")
        legendFrame = ttk.Frame(self)
        legendFrame.grid(row=1, column=3, sticky="nsew", padx=(5, 0))
        return controlsFrame, legendFrame

    def buildCategoryControls(self, controlsFrame, legendFrame, chartHeader):
        self.mode = tk.StringVar(value="stacked")
        self.renderedMode = self.mode.get()
        self.fixedCategoryOrder = tk.BooleanVar(value=True)
        self.groupSmall = tk.BooleanVar(value=True)
        self.showBudget = tk.BooleanVar(value=False)
        self.supercategoryMode = tk.BooleanVar(value=False)
        self.categoryViewMode = tk.StringVar(value="categories")
        self.savedMode = tk.BooleanVar(value=False)
        self.categoryTypes = {}
        self.categoryMerges = {}
        self.monthIncome = {}
        self.supercategoryAmounts = {}
        self.smallPercentage = Decimal(3)
        self.smallPercentageText = tk.StringVar(value="3")
        self.chartControls = createChartControls(
            self, controlsFrame, stacked=self.mode,
            stackedValues=("stacked", "columns"), stackedCommand=self.changeStackedMode,
            groupSmall=self.groupSmall, groupCommand=self.updateChart,
            percentageText=self.smallPercentageText, onPercentage=self.applySmallPercentage,
            fixedOrder=self.fixedCategoryOrder, onFixedOrder=self.updateChart, header=chartHeader)
        self.stackedControl.destroy()
        self.modeText = tk.StringVar(
            value=self.expenseModeLabel(self.mode.get()))
        self.stackedControl = ttk.Combobox(
            self.chartControls, textvariable=self.modeText,
            values=("Stacked", "Unstacked", "Cheese"),
            state="readonly", width=10)
        self.stackedControl.pack(
            side="left", padx=(4, 0),
            before=self.groupSmallOption)
        self.stackedControl.bind(
            "<<ComboboxSelected>>", self.changeExpenseMode)
        modeTrace = self.mode.trace_add(
            "write", lambda *_: self.modeText.set(
                self.expenseModeLabel(self.mode.get())))
        self.bind(
            "<Destroy>",
            lambda event: self.mode.trace_remove(
                "write", modeTrace)
            if event.widget is self else None,
            add="+")
        self.stackedOption = self.stackedControl
        self.showBudgetOption = ttk.Checkbutton(
            self.chartControls, text="Show budget", variable=self.showBudget, command=self.updateChart)
        self.showBudgetOption.pack(side="left", padx=(8, 0))
        self.budgetSummary = tk.StringVar()
        ttk.Label(
            self.chartControls,
            textvariable=self.budgetSummary).pack(
                side="left", padx=(8, 0))
        self.supercategoryOption = ttk.Checkbutton(
            self.chartControls, text="Supercategories",
            variable=self.supercategoryMode,
            command=self.changeCategoryMode)
        self.supercategoryOption.pack(
            side="left", padx=(8, 0))
        self.savedOption = ttk.Checkbutton(
            self.chartControls, text="Saved",
            variable=self.savedMode,
            command=self.toggleSavedMode)
        self.savedOption.pack(side="left", padx=(4, 0))
        self.axisMaximumText = tk.StringVar()
        self.axisMaximumEntry = ttk.Entry(
            self.axis, textvariable=self.axisMaximumText, width=9)
        self.axisAutoButton = ttk.Button(
            self.axis, text="Auto", width=5,
            command=self.resetAxisMaximum)
        self.axisMaximumEntry.bind("<Return>", self.applyAxisMaximum)
        self.axisMaximumEntry.bind("<FocusOut>", self.applyAxisMaximum)
        self.axisMinimumOverride = None
        self.axisMinimumText = tk.StringVar()
        self.axisMinimumEntry = ttk.Entry(
            self.axis, textvariable=self.axisMinimumText, width=9)
        self.axisMinimumAutoButton = ttk.Button(
            self.axis, text="Auto", width=5,
            command=self.resetAxisMinimum)
        self.axisMinimumEntry.bind(
            "<Return>", self.applyAxisMinimum)
        self.axisMinimumEntry.bind(
            "<FocusOut>", self.applyAxisMinimum)
        self.categoryOrderValue = tk.StringVar(value="OrderByAmount")
        self.categoryOrderChoice = ttk.Combobox(
            legendFrame, textvariable=self.categoryOrderValue,
            values=("OrderByAmount", "OrderByUser"), state="readonly", width=16)
        self.categoryOrderChoice.pack(side="top", fill="x", pady=(0, 4))
        self.legend = tk.Canvas(legendFrame, width=170, background="white", highlightthickness=0)
        legendHorizontal = ttk.Scrollbar(legendFrame, orient="horizontal", command=self.legend.xview)
        self.legend.configure(xscrollcommand=legendHorizontal.set)
        legendHorizontal.pack(side="bottom", fill="x")
        self.legend.pack(side="left", fill="both", expand=True)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(1, weight=1)

    def bindCategoryChartActions(self):
        self.chart.bind("<Configure>", self.drawChart)
        self.chart.bind("<Motion>", self.showBarDetails)
        self.chart.bind("<Button-1>", self.activateChart)
        self.chart.bind("<Leave>", self.hideBarDetails)
        self.chart.bind("<Double-Button-1>", self.doubleClickChart)
        self.chart.bind("<Button-3>", self.showBarMenu)
        self.axis.bind("<Button-1>", self.editAxisLimit)
        self.axis.bind("<Double-Button-1>", self.editAxisLimit)
        self.legend.bind("<Button-1>", self.activateLegendCategory)
        self.legend.bind("<Double-Button-1>", self.editLegendCategory)
        self.legend.bind("<Motion>", self.showLegendCategoryTotal)
        self.legend.bind("<Leave>", self.hideBarDetails)
        self.legend.bind("<Configure>", self.drawLegend)
        self.bind("<Destroy>", self.cancelAxisDraw, add="+")

    def cancelAxisDraw(self, event):
        if event.widget is self and self.pendingAxisDraw is not None:
            clearWidgetAfter(self, self, "pendingAxisDraw")

    def visibleChartRange(self):
        if not self.chartGroupWidth: return (0, len(self.displayRows))
        left = self.chart.canvasx(0)
        start = max(0, math.floor(left / self.chartGroupWidth))
        end = min(len(self.displayRows), math.ceil((left + self.chart.winfo_width()) / self.chartGroupWidth))
        return start, end

    def updateChartScroll(self, first, last):
        self.horizontal.set(first, last)
        if not self.showBudget.get() or self.axisMaximumOverride is not None: return
        if self.visibleChartRange() == self.axisRange or self.pendingAxisDraw is not None: return
        self.pendingAxisDraw = self.after_idle(self.redrawVisibleChart)

    def redrawVisibleChart(self):
        self.pendingAxisDraw = None
        self.drawChart()

    def changeStackedMode(self):
        if self.mode.get() != self.renderedMode and self.showBudget.get(): self.showBudget.set(False)
        self.updateChart()

    def expenseModeLabel(self, mode):
        return {
            "stacked": "Stacked",
            "columns": "Unstacked",
            "cheese": "Cheese",
        }.get(mode, "Stacked")

    def changeExpenseMode(self, event=None):
        self.mode.set({
            "Stacked": "stacked",
            "Unstacked": "columns",
            "Cheese": "cheese",
        }.get(self.modeText.get(), "stacked"))
        self.changeStackedMode()

    def doubleClickChart(self, event):
        if self.barAt(event) is not None: return self.activateChart(event)
        return selectChartMonth(self.chart, event, self.onMonthSelected, lambda month: None)
