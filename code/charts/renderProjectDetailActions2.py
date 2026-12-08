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
from manageProjectChartBars import drawGroupedBars, groupProjectBars
from formatProjectChartLayout import chartAmounts, getBarLayout
from renderProjectChartLabels import drawCompactName
from renderProjectChartSegments import createBarHitArea, drawStacked
from renderProjectChartActions1 import ProjectChartViewActions1Mixin
from renderProjectChartActions2 import ProjectChartViewActions2Mixin


class ProjectDetailChartViewActions2Mixin:
    def drawMaterials(self, x, y, width, height, bars=None, compact=None):
        self.canvas.create_text(
            x, y, text=(
                "Phases" if self.showPhases.get() else "Materials"),
            anchor="nw",
            font=("TkDefaultFont", 10, "bold"))
        if bars is None:
            bars = list(self.materialRows)
        if not bars:
            self.canvas.create_text(
                x + width // 2, y + height // 2,
                text="Add a material to show the comparison.")
            return
        maximum = max((
            max(budget, spent)
            for name, budget, spent, _, _ in bars),
            default=1) or 1
        if compact is None: compact = self.compactX.get()
        amountFont = font.Font(root=self.canvas, font="TkDefaultFont")
        amountHeight = max((amountFont.measure(
            chartAmounts(row[2], row[1]) if self.stacked.get() else
            max((str(row[1] // 100), str(row[2] // 100), formatProgress(row[3])),
                key=amountFont.measure)) for row in bars), default=0)
        top = y + 24 + (amountHeight + 4 if compact else 0)
        nameHeight = min((height + 41) * 0.3,
                         max((amountFont.measure(row[0]) for row in bars), default=0))
        bottom = max(
            top + 20,
            y + height - (nameHeight if compact else 42))
        groupWidth = width / len(bars)
        barWidth = min(28, max(8, groupWidth / 5))
        for index, (name, budget, spent, progress, identifier) in enumerate(bars):
            center = x + index * groupWidth + groupWidth / 2
            barMaximum = (
                maximum if self.proportional.get()
                else max(budget, spent) or 1)
            itemTag = f"materialItem{identifier}" if identifier is not None else "materialGrouped"
            if identifier is not None and self.onOpenTickets is not None:
                openItems = lambda materialId=identifier: self.onOpenTickets(materialId)
                createBarHitArea(
                    self.canvas, center, top, bottom, barWidth, barMaximum, budget, spent,
                    self.stacked.get(), openItems, openItems)
            elif identifier is None and self.groupedMaterialIds and self.onOpenGroup is not None:
                openItems = lambda: self.onOpenGroup(self.groupedMaterialIds)
                createBarHitArea(
                    self.canvas, center, top, bottom, barWidth, maximum, budget, spent,
                    self.stacked.get(), openItems, openItems)
            if self.stacked.get():
                drawStacked(
                    self.canvas, center, top, bottom, barWidth, barMaximum,
                    budget, spent, progress, self.COLORS, "material", itemTag)
                self.canvas.create_text(
                    center,
                    y + 20 if compact else bottom - (bottom - top) * max(budget, spent) / maximum - 3,
                    text=chartAmounts(spent, budget), angle=90 if compact else 0,
                    anchor="e" if compact else "s", font="TkDefaultFont",
                    tags=("material", "chartAmounts", itemTag))
            else:
                values = (
                    ("Budget", budget),
                    ("Spent", spent),
                    ("Progress", int(budget * progress / 100)))
                drawGroupedBars(
                    self.canvas, center, top, bottom, barWidth,
                    barMaximum, values, self.COLORS, "material", progress, compact, y + 20, itemTag)
                if spent > budget and spent:
                    self.canvas.create_rectangle(
                        center,
                        bottom - (bottom - top) * budget / barMaximum,
                        center + barWidth, bottom,
                        outline="#b42318", width=2,
                        tags=("materialOver", itemTag))
            if compact:
                drawCompactName(
                    self, center, bottom, name,
                    "",
                    "material", height + 41, itemTag)
            else:
                self.canvas.create_text(
                    center, bottom + 4, text=name,
                    anchor="n", font="TkDefaultFont",
                    tags=("material", itemTag))
            if identifier is not None and self.onOpenTickets is not None:
                bindChartActions(self.canvas, itemTag, openItems, openItems)
            elif identifier is None and self.groupedMaterialIds and self.onOpenGroup is not None:
                bindChartActions(self.canvas, itemTag, openItems, openItems)
            bindChartTooltip(
                self.canvas, itemTag,
                f"{name}\nBudget: {formatAmount(budget)}"
                f"\nSpent: {formatAmount(spent)}"
                f"\nProgress: {formatProgress(progress)}")
