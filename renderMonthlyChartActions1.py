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

SUMMARY_COLORS = {
    "income": "#399a64",
    "expenses": "#d45d5d",
    "profit": "#4875c1"}


class MonthlyChartActions1Mixin:
    def __init__(self, parent, onMonthSelected=None, onMovementSelected=None, onMonthToggled=None,
                 onLegendColor=None, onLegendMovements=None, onLegendToggle=None,
                 onSplitMovements=None):
        super().__init__(parent, padding=4)
        self.rows = []
        self.error = None
        self.dateDescending = True
        self.legendColors = dict(SUMMARY_COLORS)
        self.disabledKinds = set()
        self.legendIndex = 0
        self.onLegendColor = onLegendColor
        self.onSplitMovements = onSplitMovements
        legendFrame = ttk.Frame(self)
        legendFrame.grid(row=0, column=2, sticky="nsew", padx=(5, 0))
        self.legend = tk.Canvas(legendFrame, width=170, background="white", highlightthickness=0, takefocus=True)
        legendHorizontal = ttk.Scrollbar(legendFrame, orient="horizontal", command=self.legend.xview)
        self.legend.configure(xscrollcommand=legendHorizontal.set)
        legendHorizontal.pack(side="bottom", fill="x")
        self.legend.pack(side="left", fill="both", expand=True)
        self.legend.bind("<Button-1>", self.activateLegendItem)
        self.legend.bind("<Double-Button-1>", self.editLegendItem)
        self.legend.bind("<Configure>", self.drawLegend)
        self.legend.bind("<FocusIn>", self.drawLegend)
        self.legend.bind("<FocusOut>", self.drawLegend)
        self.legend.bind("<Up>", lambda event: self.moveLegendFocus(-1))
        self.legend.bind("<Down>", lambda event: self.moveLegendFocus(1))
        self.legend.bind("<space>", self.toggleFocusedLegend)
        self.legend.bind("<Return>", self.activateFocusedLegend)
        self.chart = tk.Canvas(self, background="white", highlightthickness=0, height=140)
        scrollbar = ttk.Scrollbar(self, orient="horizontal", command=self.chart.xview)
        self.chart.configure(xscrollcommand=scrollbar.set)
        self.chart.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=1, column=0, sticky="ew")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self.chart.bind("<Configure>", self.drawChart)
        self.onMonthSelected = onMonthSelected
        self.onMovementSelected = onMovementSelected
        self.onMonthToggled = onMonthToggled
        self.selectedMonths = set()
        self.onLegendMovements = onLegendMovements
        self.onLegendToggle = onLegendToggle
        self.chart.bind("<Button-1>", self.selectChartMovement)
        self.chart.bind("<Double-Button-1>", self.doubleClickChart)
        self.chart.bind("<Button-3>", self.showChartSplitMenu)

    def chartPoint(self, event):
        x, y = self.chart.canvasx(event.x), self.chart.canvasy(event.y)
        for item in reversed(self.chart.find_overlapping(x, y, x, y)):
            tags = self.chart.gettags(item)
            month = next(
                (tag[6:] for tag in tags if tag.startswith("month:")),
                None)
            kind = next(
                (name for name in ("income", "expenses", "profit")
                 if name in tags or f"{name}-label" in tags), None)
            if month and kind: return month, kind
        return None

    def showChartSplitMenu(self, event):
        point = self.chartPoint(event)
        if point is None or self.onSplitMovements is None: return
        month, kind = point
        menu = tk.Menu(self.chart, tearoff=False)
        menu.add_command(
            label="View movements",
            command=lambda: self.onMovementSelected(
                month, {"income": "Ingreso", "expenses": "Gasto",
                        "profit": None}[kind], kind.title()))
        menu.add_separator()
        for label, mode in (
                ("Split in other SQL...", "database"),
                ("Split in category...", "category"),
                ("Split in categories...", "categories")):
            menu.add_command(
                label=label,
                command=lambda selected=mode:
                    self.onSplitMovements(month, kind, selected))
        menu.post(event.x_root, event.y_root)
        return "break"

    def activateLegend(self, kind):
        if kind not in self.disabledKinds and self.onLegendMovements is not None:
            self.onLegendMovements(kind)

    def drawLegend(self, event=None):
        drawChartLegend(self.legend, [
            (kind.title(), self.legendColors[kind], kind in self.disabledKinds)
            for kind in self.legendKinds])
        if str(self.legend.tk.call("focus")) == str(self.legend):
            x1, y1, x2, y2 = self.legend.bbox(f"legend-category:{self.legendIndex}")
            self.legend.create_rectangle(x1 - 2, y1 - 2, x2 + 2, y2 + 2,
                                         outline="#4875c1", tags=("legend-focus",))
            self.legend.tag_lower("legend-focus")

    def legendItemAt(self, event):
        x, y = self.legend.canvasx(event.x), self.legend.canvasy(event.y)
        for item in reversed(self.legend.find_overlapping(x, y, x, y)):
            tags = self.legend.gettags(item)
            index = next((int(tag.split(":", 1)[1]) for tag in tags
                          if tag.startswith("legend-category:")), None)
            if index is not None: return self.legendKinds[index], tags
        return None, ()

    def activateLegendItem(self, event):
        kind, tags = self.legendItemAt(event)
        if kind is None: return
        self.legendIndex = self.legendKinds.index(kind)
        self.legend.focus_set()
        if "legend-checkbox" in tags and self.onLegendToggle is not None:
            self.onLegendToggle(kind)
        elif "legend-name" in tags:
            self.activateLegend(kind)
        return "break"

    def editLegendItem(self, event):
        kind, tags = self.legendItemAt(event)
        if kind is None: return
        if ("legend-color" in tags or "legend-name" in tags) and self.onLegendColor is not None:
            self.onLegendColor(kind)
        return "break"

    def moveLegendFocus(self, offset):
        self.legendIndex = max(0, min(len(self.legendKinds) - 1, self.legendIndex + offset))
        self.drawLegend()
        return "break"

    def toggleFocusedLegend(self, event):
        if self.onLegendToggle is not None: self.onLegendToggle(self.legendKinds[self.legendIndex])
        return "break"

    def activateFocusedLegend(self, event):
        self.activateLegend(self.legendKinds[self.legendIndex])
        return "break"

    def doubleClickChart(self, event):
        x, y = self.chart.canvasx(event.x), self.chart.canvasy(event.y)
        for item in reversed(self.chart.find_overlapping(x, y, x, y)):
            if "month-check" in self.chart.gettags(item): return "break"
            if any(tag in self.chart.gettags(item) for tag in ("income", "expenses", "profit", "income-label", "expenses-label", "profit-label")):
                return self.selectChartMovement(event)
        return selectChartMonth(self.chart, event, self.onMonthSelected, lambda month: None)

    def selectChartMovement(self, event):
        x, y = self.chart.canvasx(event.x), self.chart.canvasy(event.y)
        for item in reversed(self.chart.find_overlapping(x, y, x, y)):
            tags = self.chart.gettags(item)
            month = next((tag[6:] for tag in tags if tag.startswith("month:")), None)
            kind = next((name for name in ("income", "expenses", "profit")
                         if name in tags or f"{name}-label" in tags), None)
            if month and kind and self.onMovementSelected is not None:
                self.onMovementSelected(month, {"income": "Ingreso", "expenses": "Gasto", "profit": None}[kind], kind.title())
                return "break"
        def allMovements(month):
            if self.onMovementSelected is not None:
                self.onMovementSelected(month, None, "All movements")
        return selectChartMonth(self.chart, event, allMovements, self.onMonthToggled)
