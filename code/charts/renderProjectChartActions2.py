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
from manageProjectChartBars import (
    drawGroupedBars, drawOverview, groupProjectBars)
from renderProjectChartBudget import (
    drawBudgetPie, drawSharedBudgetPieLegend)
from formatProjectChartLayout import chartAmounts, getBarLayout
from renderProjectChartLabels import drawCompactName
from renderProjectChartSegments import createBarHitArea, drawStacked


class ProjectChartViewActions2Mixin:
    def draw(self, event=None):
        cancelChartActions(self.canvas)
        if self.labelTooltip is not None: self.labelTooltip.withdraw()
        self.canvas.delete("all")
        percentage = self.groupingPercentage()
        sourceBars = [
            (name, budget, spent, progress, identifier)
            for name, budget, spent, _, progress, _, identifier in self.rows]
        viewportWidth = max(self.canvas.winfo_width(), 1)
        leftWidth = min(440, max(320, viewportWidth * 0.52))
        height = max(self.canvas.winfo_height(), 1)
        if not self.rows:
            self.canvas.create_text(
                viewportWidth // 2, height // 2,
                text=(
                    "No projects to show."
                    if self.showFinished.get() is False
                    and projectRows(self.connection)
                    else "Add a project to show the project chart."))
            self.canvas.configure(
                scrollregion=(0, 0, viewportWidth, height))
            return
        overviewBottom = drawOverview(
            self.canvas, 12, 8, leftWidth - 24,
            "All projects overview", self.overviewMetrics, spacing=22)
        pieTop = overviewBottom + 12
        pieWidth = (leftWidth - 24) / 3
        pieSets = (
                ("Budget by project",
                 [(row[0], row[1]) for row in self.rows],
                 "budgetPie", "No budget to show."),
                ("Spent by project",
                 [(row[0], row[2]) for row in self.rows],
                 "spentPie", "No spent to show."),
                ("Progress by project",
                 [(row[0], row[3]) for row in self.rows],
                 "progressPie", "No progress to show."))
        for index, (title, values, tag, emptyText) in enumerate(pieSets):
            drawBudgetPie(
                self.canvas, 12 + index * pieWidth, pieTop,
                pieWidth - 8, title, values, percentage,
                min(height, pieTop + 78), maxDiameter=52,
                tag=tag, emptyText=emptyText, compact=True,
                showLegend=False)
        drawSharedBudgetPieLegend(
            self.canvas, 12, pieTop + 80,
            leftWidth - 24, max(0, height - pieTop - 82),
            pieSets[0][1], percentage)
        comparisonLeft = max(
            leftWidth, self.canvas.bbox("projectPies")[2] + 12)
        nameFont = font.nametofont("TkDefaultFont", root=self.canvas)
        sourceWidths = [
            max(140, nameFont.measure(row[0]) + 16)
            for row in sourceBars]
        available = viewportWidth - comparisonLeft - 28
        if percentage is None and sum(sourceWidths) > available:
            self.enableCompactX()
        compact = self.compactX.get()
        bars = (
            sourceBars if compact
            else groupProjectBars(sourceBars, percentage))
        groupedIds = (
            tuple(row[4] for row in splitSmallRows(
                sourceBars, percentage)[1])
            if percentage is not None and not compact else ())
        widths = sourceWidths if compact else [
            max(140, nameFont.measure(row[0]) + 16)
            for row in bars]
        compact, groupWidths = getBarLayout(
            widths, available, 34 if self.stacked.get() else 70,
            compact)
        width = max(viewportWidth, comparisonLeft + sum(groupWidths) + 28)
        extraWidth = 0 if compact else (width - comparisonLeft - 20 - sum(groupWidths)) / len(bars)
        groupWidths = [groupWidth + extraWidth for groupWidth in groupWidths]
        self.canvas.create_text(
            comparisonLeft + 8, 8, text="Projects", anchor="nw",
            font=("TkDefaultFont", 10, "bold"))
        maximum = max(
            (max(row[1], row[2]) for row in bars),
            default=1) or 1
        amountFont = font.Font(root=self.canvas, font="TkDefaultFont")
        amountHeight = max((amountFont.measure(
            chartAmounts(row[2], row[1]) if self.stacked.get() else
            max((str(row[1] // 100), str(row[2] // 100), formatProgress(row[3])),
                key=amountFont.measure)) for row in bars), default=0)
        top = 32 + (amountHeight + 4 if compact else 0)
        centers = []
        left = comparisonLeft + 8
        for groupWidth in groupWidths:
            centers.append(left + groupWidth / 2)
            left += groupWidth
        names = ([self.canvas.create_text(center, 0, text=row[0], anchor="n")
                  for center, row in zip(centers, bars)] if not compact else [])
        nameHeight = (max(self.canvas.bbox(item)[3] - self.canvas.bbox(item)[1] for item in names)
                      if names else min(height * 0.3, max((amountFont.measure(
                          f"{row[0]} · {'Closed' if row[3] >= 100 else 'Open'} · {formatProgress(row[3])}")
                          for row in bars), default=0)))
        statusProbe = self.canvas.create_text(0, 0, text="Open · 100%", anchor="n")
        statusHeight = self.canvas.bbox(statusProbe)[3] - self.canvas.bbox(statusProbe)[1]
        self.canvas.delete(statusProbe)
        bottom = max(top + 20, height - nameHeight - (14 if compact else statusHeight + 17))
        self.drawProjectBars(
            bars, groupedIds, viewportWidth, height, top, bottom,
            centers, groupWidths, names, nameHeight, statusHeight,
            maximum, compact)
        self.canvas.configure(
            scrollregion=(0, 0, width, height))

    def drawProjectBars(
            self, bars, groupedIds, viewportWidth, height, top, bottom,
            centers, groupWidths, names, nameHeight, statusHeight,
            maximum, compact):
        for index, (name, budget, spent, progress, identifier) in enumerate(bars):
            center = centers[index]
            barWidth = min(28, max(8, groupWidths[index] / 5))
            tag = f"project{identifier}" if identifier is not None else "projectGrouped"
            status = "Closed" if progress >= 100 else "Open"
            amounts = {
                "Budget": budget,
                "Spent": spent,
                "Progress": int(budget * progress / 100)}
            values = tuple(
                (kind, amounts[kind]) for kind in self.SERIES)
            barMaximum = (
                maximum if self.proportional.get()
                else max(budget, spent) or 1)
            if identifier is not None and self.onOpenProject is not None:
                openProject = lambda projectId=identifier: self.openProject(projectId)
                openTickets = ((lambda projectId=identifier: self.onOpenTickets(projectId))
                               if self.onOpenTickets is not None else None)
                createBarHitArea(
                    self.canvas, center, top, bottom, barWidth, barMaximum, budget, spent,
                    self.stacked.get(), openProject, openTickets)
            elif identifier is None and groupedIds and self.onOpenGroup is not None:
                openGroup = lambda: self.onOpenGroup(groupedIds)
                createBarHitArea(
                    self.canvas, center, top, bottom, barWidth, maximum, budget, spent,
                    self.stacked.get(), openGroup, openGroup)
            if self.stacked.get():
                drawStacked(
                    self.canvas, center, top, bottom, barWidth, barMaximum,
                    budget, spent, progress, self.COLORS, tag)
                self.canvas.create_text(
                    center, 28 if compact else bottom - (bottom - top) * max(budget, spent) / maximum - 3,
                    text=chartAmounts(spent, budget), angle=90 if compact else 0,
                    anchor="e" if compact else "s", font="TkDefaultFont",
                    tags=(tag, "chartAmounts"))
            else:
                drawGroupedBars(
                    self.canvas, center, top, bottom, barWidth,
                    barMaximum, values, self.COLORS, tag, progress, compact)
            if compact:
                drawCompactName(self, center, bottom, name,
                                f"{status} · {formatProgress(progress)}", tag, height)
            else:
                nameItem = names[index]
                self.canvas.coords(nameItem, center, bottom + 4)
                self.canvas.addtag_withtag(tag, nameItem)
                self.canvas.create_text(
                    center, self.canvas.bbox(nameItem)[3] + 2,
                    text=f"{status} · {formatProgress(progress)}", anchor="n",
                    fill="#555555", tags=(tag,))
            if identifier is not None:
                openProject = lambda projectId=identifier: self.openProject(projectId)
                openTickets = ((lambda projectId=identifier: self.onOpenTickets(projectId))
                               if self.onOpenTickets is not None else None)
                bindChartActions(self.canvas, tag, openProject, openTickets)
            elif groupedIds and self.onOpenGroup is not None:
                bindChartActions(self.canvas, tag, openGroup, openGroup)
            bindChartTooltip(
                self.canvas, tag,
                f"{name}\nBudget: {formatAmount(budget)}"
                f"\nSpent: {formatAmount(spent)}"
                f"\nProgress: {formatProgress(progress)}")

    def openProject(self, projectId):
        if self.onOpenProject is not None:
            self.onOpenProject(projectId)
        return "break"
