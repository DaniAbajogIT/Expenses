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
    loadProjectDetailChart, loadProjectDetailPhaseChart)
from projectTickets.loadProjectData import isProjectPhase
from chartTooltip import bindChartTooltip
from manageProjectChartBars import drawOverview, groupProjectBars
from renderProjectChartBudget import drawBudgetPie
from formatProjectChartLayout import bindStacked, getBarLayout
from renderProjectChartActions1 import ProjectChartViewActions1Mixin
from renderProjectChartActions2 import ProjectChartViewActions2Mixin


class ProjectDetailChartViewActions1Mixin:
    def __init__(self, parent, connection, projectId, stacked=None, getMaterialOrder=None,
                 groupSmall=None, groupPercentage=None, chartHeader=None, compactX=None,
                 onOpenTickets=None, onOpenGroup=None,
                 proportional=None):
        super().__init__(parent)
        self.connection = connection
        self.projectId = projectId
        self.getMaterialOrder = getMaterialOrder
        self.onOpenTickets = onOpenTickets
        self.onOpenGroup = onOpenGroup
        self.projectMetrics = (0, 0, 0, 0)
        self.showPhases = tk.BooleanVar(value=False)
        self.materialRows = []
        self.phaseLabels = {}
        header = ttk.Frame(self)
        header.pack(fill="x")
        chartFrame = ttk.Frame(self)
        chartFrame.pack(fill="both", expand=True, pady=(4, 0))
        self.canvas = tk.Canvas(
            chartFrame, height=310, background="white",
            highlightthickness=0)
        horizontal = ttk.Scrollbar(
            chartFrame, orient="horizontal",
            command=self.canvas.xview)
        self.canvas.configure(xscrollcommand=horizontal.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        horizontal.grid(row=1, column=0, sticky="ew")
        chartFrame.rowconfigure(0, weight=1)
        chartFrame.columnconfigure(0, weight=1)
        self.canvas.bind("<Configure>", self.draw)
        bindStacked(self, stacked, default=True)
        self.proportional = (
            proportional if proportional is not None
            else tk.BooleanVar(master=self, value=True))
        proportionalTrace = self.proportional.trace_add(
            "write", lambda *_: self.draw()
            if self.winfo_exists() else None)
        self.bind(
            "<Destroy>",
            lambda event: self.proportional.trace_remove(
                "write", proportionalTrace)
            if event.widget is self else None,
            add="+")
        self.bindGroupSmall(groupSmall, groupPercentage)
        self.bindCompact(compactX)
        self.chartControls = createChartControls(
            self, header, stacked=self.stacked,
            groupSmall=self.groupSmall, percentageText=self.smallPercentageText,
            onPercentage=self.applySmallPercentage, header=chartHeader)
        self.addCompactControl()
        self.proportionalOption = ttk.Checkbutton(
            self.chartControls, text="Proportional",
            variable=self.proportional)
        self.proportionalOption.pack(
                side="left", padx=(8, 0))
        ttk.Checkbutton(
            self.chartControls, text="Phases",
            variable=self.showPhases,
            command=self.refresh).pack(side="left", padx=(8, 0))
        self.refresh()

    def refresh(self):
        self.projectMetrics, materialRows = loadProjectDetailChart(
            self.connection, self.projectId)
        phaseRows, self.phaseLabels = loadProjectDetailPhaseChart(
            self.connection, self.projectId)
        self.materialRows = (
            phaseRows if self.showPhases.get() else
            [row for row in materialRows if not isProjectPhase(row[0])])
        if self.getMaterialOrder is not None and self.getMaterialOrder() == "ByStatus":
            self.materialRows.sort(key=lambda row: row[3] >= 100)
        self.draw()

    def draw(self, event=None):
        cancelChartActions(self.canvas)
        if self.labelTooltip is not None: self.labelTooltip.withdraw()
        self.canvas.delete("all")
        percentage = self.groupingPercentage()
        viewportWidth = max(self.canvas.winfo_width(), 1)
        height = max(self.canvas.winfo_height(), 1)
        leftWidth = min(
            400, max(250, viewportWidth * 0.36))
        if self.projectMetrics == (0, 0, 0, 0) and not self.materialRows:
            self.canvas.create_text(
                viewportWidth // 2, height // 2,
                text="Add a project to show its overview.")
            self.canvas.configure(
                scrollregion=(0, 0, viewportWidth, height))
            return
        overviewBottom = drawOverview(
            self.canvas, 12, 8, leftWidth - 24, "Project", self.projectMetrics, spacing=22)
        pieTop = overviewBottom + 12
        drawBudgetPie(
            self.canvas, 12, pieTop, leftWidth - 24,
            "Budget by phase" if self.showPhases.get()
            else "Budget by material",
            [(row[0], row[1]) for row in self.materialRows], percentage, height,
            maxDiameter=max(0, height - pieTop - 34))
        comparisonLeft = max(leftWidth, self.canvas.bbox("budgetPie")[2] + 12)
        nameFont = font.nametofont("TkDefaultFont", root=self.canvas)
        sourceWidths = [
            max(110, nameFont.measure(row[0]) + 15)
            for row in self.materialRows]
        available = viewportWidth - comparisonLeft - 28
        if sum(sourceWidths) > available: self.enableCompactX()
        compact = self.compactX.get()
        bars = list(self.materialRows)
        self.groupedMaterialIds = ()
        widths = [
            max(110, nameFont.measure(row[0]) + 15)
            for row in bars]
        compact, groupWidths = getBarLayout(
            widths, available,
            28 if self.stacked.get() else 70, compact)
        materialWidth = (
            sum(groupWidths)
            if compact
            else max(240, sum(groupWidths)))
        width = max(viewportWidth, comparisonLeft + materialWidth + 28)
        self.drawMaterials(
            comparisonLeft + 8, 8,
            materialWidth if compact else max(1, width - comparisonLeft - 20),
            height - 41, bars, compact)
        self.canvas.configure(
            scrollregion=(0, 0, width, height))
