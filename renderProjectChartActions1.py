import tkinter as tk
from decimal import Decimal
from tkinter import font, ttk
from bindChartActions import bindChartActions, cancelChartActions
from createChartControls import createChartControls, readChartPercentage
from formatAmount import formatAmount
from formatProgress import formatProgress
from groupCatalogRows import groupCatalogRows, groupedLabel, splitSmallRows
from manageProjects import projectRows
from showExpenseCategories import categoryColor
from projectTickets.loadProjectCharts import (
    loadProjectChartOverview, loadProjectChartRows,
    loadProjectDetailChart)
from chartTooltip import bindChartTooltip
from formatProjectChartLayout import bindStacked


class ProjectChartViewActions1Mixin:
    def __init__(
            self, parent, connection, onChange,
            onOpenProject=None, deferRefresh=False, chartHeader=None, onOpenTickets=None,
            onOpenGroup=None):
        super().__init__(parent, padding=6)
        self.connection = connection
        self.onChange = onChange
        self.onOpenProject = onOpenProject
        self.onOpenTickets = onOpenTickets
        self.onOpenGroup = onOpenGroup
        self.rows = []
        self.overviewMetrics = (0, 0, 0, 0)
        header = ttk.Frame(self)
        header.pack(fill="x")
        self.summary = tk.StringVar()
        self.showFinished = tk.BooleanVar(value=False)
        chartFrame = ttk.Frame(self)
        chartFrame.pack(fill="both", expand=True, pady=(6, 0))
        self.canvas = tk.Canvas(
            chartFrame, background="white", highlightthickness=0)
        horizontal = ttk.Scrollbar(
            chartFrame, orient="horizontal",
            command=self.canvas.xview)
        self.canvas.configure(xscrollcommand=horizontal.set)
        self.canvas.grid(
            row=0, column=0, sticky="nsew")
        horizontal.grid(row=1, column=0, sticky="ew")
        chartFrame.rowconfigure(0, weight=1)
        chartFrame.columnconfigure(0, weight=1)
        self.canvas.bind("<Configure>", self.draw)
        bindStacked(self, default=True)
        self.proportional = tk.BooleanVar(
            master=self, value=True)
        proportionalTrace = self.proportional.trace_add(
            "write", lambda *_: self.draw()
            if self.winfo_exists() else None)
        self.bind(
            "<Destroy>",
            lambda event: self.proportional.trace_remove(
                "write", proportionalTrace)
            if event.widget is self else None,
            add="+")
        self.bindGroupSmall()
        self.bindCompact()
        self.chartControls = createChartControls(
            self, header, stacked=self.stacked,
            groupSmall=self.groupSmall, percentageText=self.smallPercentageText,
            onPercentage=self.applySmallPercentage, showFinished=self.showFinished,
            onShowFinished=self.refresh, header=chartHeader)
        self.addCompactControl()
        self.proportionalOption = ttk.Checkbutton(
            self.chartControls, text="Proportional",
            variable=self.proportional)
        self.proportionalOption.pack(
                side="left", padx=(8, 0))
        ttk.Label(self.chartControls, textvariable=self.summary).pack(side="left", padx=(12, 0))
        if not deferRefresh: self.refresh()

    def chartRows(self):
        return loadProjectChartRows(
            self.connection, self.showFinished.get())

    def refresh(self):
        self.rows = self.chartRows()
        self.overviewMetrics = loadProjectChartOverview(
            self.connection, self.showFinished.get())
        budget = sum(row[1] for row in self.rows)
        spent = sum(row[2] for row in self.rows)
        self.summary.set(
            f"Budget: {formatAmount(budget)}"
            f" | Spent: {formatAmount(spent)}"
            f" | Remaining: {formatAmount(budget - spent)}")
        self.draw()
