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


SERIES = ("Budget", "Spent", "Progress")
COLORS = {"Budget": "#7aa6d8", "Spent": "#d96868", "Progress": "#74b779"}



from manageProjectChartBars import groupProjectBars, drawOverview, drawGroupedBars
from renderProjectChartBudget import drawBudgetPie
from formatProjectChartLayout import bindStacked, formatChartAmount, chartAmounts, getBarLayout, shortenChartLabel
from renderProjectChartLabels import drawCompactName
from renderProjectChartSegments import drawStacked, createBarHitArea

























class ProjectGroupingMixin:
    def bindCompact(self, compact=None):
        self.compactX = compact if compact is not None else tk.BooleanVar(master=self, value=False)
        self.labelTooltip = None
        self.changingCompact = False
        trace = self.compactX.trace_add(
            "write", lambda *_: self.draw()
            if not self.changingCompact else None)
        def cleanup(event):
            if event.widget is not self: return
            self.compactX.trace_remove("write", trace)
            if self.labelTooltip is not None: self.labelTooltip.destroy()
        self.bind("<Destroy>", cleanup, add="+")

    def enableCompactX(self):
        if self.compactX.get(): return
        self.changingCompact = True
        self.compactX.set(True)
        self.changingCompact = False

    def addCompactControl(self):
        self.compactOption = ttk.Checkbutton(
            self.chartControls, text="Compact X", variable=self.compactX)
        self.compactOption.pack(side="left", padx=(4, 0))

    def bindGroupSmall(self, groupSmall=None, groupPercentage=None):
        self.groupSmall = groupSmall if groupSmall is not None else tk.BooleanVar(master=self, value=True)
        self.groupPercentage = groupPercentage if groupPercentage is not None else tk.StringVar(master=self, value="3")
        self.smallPercentageText = tk.StringVar(master=self, value=self.groupPercentage.get())
        def updatePercentage(*_):
            self.smallPercentageText.set(self.groupPercentage.get())
            self.draw()
        groupTrace = self.groupSmall.trace_add("write", lambda *_: self.draw())
        percentageTrace = self.groupPercentage.trace_add("write", updatePercentage)
        def removeTraces(event):
            if event.widget is not self: return
            self.groupSmall.trace_remove("write", groupTrace)
            self.groupPercentage.trace_remove("write", percentageTrace)
        self.bind("<Destroy>", removeTraces, add="+")

    def applySmallPercentage(self, event=None):
        percentage = readChartPercentage(self, self.smallPercentageText, self.groupPercentage.get())
        if percentage is None: return
        self.groupPercentage.set(str(percentage))

    def groupingPercentage(self):
        return Decimal(self.groupPercentage.get()) if self.groupSmall.get() else None


from renderProjectChartActions1 import ProjectChartViewActions1Mixin
from renderProjectChartActions2 import ProjectChartViewActions2Mixin

class ProjectChartView(ProjectChartViewActions1Mixin, ProjectChartViewActions2Mixin, ProjectGroupingMixin, ttk.Frame):
    SERIES = SERIES
    COLORS = COLORS


from renderProjectDetailActions1 import ProjectDetailChartViewActions1Mixin
from renderProjectDetailActions2 import ProjectDetailChartViewActions2Mixin

class ProjectDetailChartView(ProjectDetailChartViewActions1Mixin, ProjectDetailChartViewActions2Mixin, ProjectGroupingMixin, ttk.Frame):
    COLORS = COLORS
