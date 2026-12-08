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
from showExpenseCategories import (
    categoryColor, categoryLabel, comfortableAxisMaximum,
    drawMonthCheck, stableCategoryColor)


def comfortableAxisMaximum(values):
    positive = sorted(value for value in values if value > 0)
    maximum = positive[-1] if positive else 0
    if len(positive) < 3: return maximum
    multipleOutliers = (
        len(positive) >= 4
        and positive[-2] >= positive[-3] * 2
        and maximum >= positive[-3] * 2)
    singleOutlier = (
        len(positive) >= 3
        and maximum >= positive[-2] * 3)
    if multipleOutliers or singleOutlier:
        baseline = positive[-3] if multipleOutliers else positive[-2]
        target = baseline * 115 // 100
        magnitude = 10 ** (len(str(target)) - 1)
        rounded = min(
            (multiple * magnitude
             for multiple in (1, 2, 5, 10)
             if multiple * magnitude >= target),
            default=target)
        return min(maximum, max(rounded, baseline))
    return maximum


from renderExpenseCategoryRows import RenderExpenseCategoryRowsMixin


class ExpenseCategoryChartActions4Mixin(RenderExpenseCategoryRowsMixin):
    def drawChart(self, event=None):
        self.hideBarDetails()
        self.chart.delete("all")
        self.axis.delete("all")
        self.barDetails.clear()
        rows = self.displayRows
        categories = self.chartCategories()
        cheese = self.mode.get() == "cheese"
        stacked = self.mode.get() == "stacked"
        if cheese:
            self.budgetSummary.set("")
            return self.drawCheeseChart(
                rows, categories)
        axisFont = font.nametofont("TkDefaultFont", root=self.chart)
        defaultSize = abs(axisFont.actual("size"))
        self.labelFonts = [axisFont] + [font.Font(root=self.chart, family=axisFont.actual("family"),
                                                  size=size) for size in range(defaultSize - 1, 2, -1)]
        labels = [
            self.chartAmountText(
                values.get(category, 0), month, category)
            for month, values in rows for category in categories]
        barWidth = max(24 if stacked else 22, max((self.labelFonts[-1].measure(label) + 4 for label in labels), default=0))
        slotWidth = barWidth + 4
        segments = {month: self.rowChartSegments(categories, month, values, stacked) for month, values in rows}
        slotCount = (
            max((len(ordered) for ordered in segments.values()), default=0)
            if self.showBudget.get() or not stacked
            else len(categories))
        groupWidth = max(44, barWidth + 8 if stacked else slotCount * slotWidth + 8,
                         max((axisFont.measure(month) + 4 for month, _ in rows), default=0))
        width = max(self.chart.winfo_width(), len(rows) * groupWidth + 10)
        height = max(self.chart.winfo_height(), 1)
        self.chart.configure(scrollregion=(0, 0, width, height))
        if self.resetChartScroll:
            self.chart.xview_moveto(0 if self.dateDescending else 1)
            self.resetChartScroll = False
        self.chartGroupWidth = (width - 10) / len(rows) if rows else 0
        self.axisRange = self.visibleChartRange()
        axisRows = rows[slice(*self.axisRange)] if self.showBudget.get() else rows
        samples = [
            value for _, values in axisRows
            for category, value in values.items()
            if category != "Saved"]
        if stacked:
            samples = []
            for month, values in axisRows:
                cumulative = 0
                for _, category in segments[month]:
                    if category == "Saved": continue
                    cumulative += values.get(category, 0)
                    samples.append(cumulative)
        budgetMaximum = 0
        if (self.showBudget.get()
                and not self.supercategoryMode.get()):
            for month, values in axisRows:
                cumulative = 0
                for _, category in segments[month]:
                    value = values.get(category, 0)
                    budget = self.categoryBudget(month, category)
                    if budget is not None:
                        budgetMaximum = max(budgetMaximum, cumulative + budget if stacked else budget)
                    if stacked: cumulative += value
        automaticMaximum = (
            max(samples, default=0)
            if self.showBudget.get()
            else comfortableAxisMaximum(samples))
        if self.supercategoryMode.get():
            maximum = self.axisMaximumOverride or 100
        else:
            maximum = (
                self.axisMaximumOverride
                or max(automaticMaximum, math.ceil(budgetMaximum))
                or 1)
        minimum = (
            max(-20, min([
                0, *(value for _, values in rows
                     for value in values.values())]))
            if self.supercategoryMode.get() else 0)
        if (self.categoryViewMode.get() == "saved"
                and any(
                    values.get("Saved", 0) < 0
                    for _, values in rows)):
            minimum = -maximum / 10
        if (self.supercategoryMode.get()
                and self.axisMinimumOverride is not None):
            minimum = self.axisMinimumOverride
        if not self.axisMaximumEntry.winfo_manager():
            self.axisMaximumText.set(
                f"{maximum:g}%"
                if self.supercategoryMode.get()
                else formatAmount(maximum))
        maximumLabel = (
            f"{maximum:g}%"
            if self.supercategoryMode.get()
            else formatAmount(maximum))
        left = max(75, axisFont.measure(maximumLabel) + 12)
        self.axis.configure(width=left, scrollregion=(0, 0, left, height))
        if not rows:
            self.chart.create_text(width // 2, height // 2, text=self.error or "No expenses.", width=max(width - 20, 1))
            return
        top, bottom = 28, height - 44
        steps = max(1, min(4, (bottom - top) // 22))
        for step in range(steps + 1):
            y = bottom - (bottom - top) * step / steps
            self.chart.create_line(0, y, width - 10, y, fill="#dddddd")
            tags = (
                ("axis-label", "axis-maximum")
                if step == steps
                else ("axis-label", "axis-minimum")
                if step == 0
                else ("axis-label",))
            self.axis.create_text(
                left - 8, y,
                text=(
                    f"{minimum + (maximum - minimum) * step / steps:g}%"
                    if self.supercategoryMode.get()
                    else formatAmount(
                        round(minimum + (maximum - minimum)
                              * step / steps))),
                anchor="e", tags=tags)
        groupWidth = self.chartGroupWidth
        budgetSummaries = {}
        if self.showBudget.get():
            for month, values in rows:
                orderedCategories = [
                    category for _, category in segments[month]]
                spent = sum(
                    values.get(category, 0)
                    for category in orderedCategories
                    if category != "Saved")
                budget = sum(
                    self.categoryBudget(month, category) or 0
                    for category in orderedCategories
                    if category != "Saved")
                budgetSummaries[month] = (
                    spent, budget,
                    round(spent * 100 / budget)
                    if budget else None)
            totalSpent = sum(
                spent for spent, _, _ in budgetSummaries.values())
            totalBudget = sum(
                budget for _, budget, _ in budgetSummaries.values())
            self.budgetSummary.set(
                f"{formatAmount(totalSpent)} / "
                f"{formatAmount(round(totalBudget))} (budget)")
        else:
            self.budgetSummary.set("")
        if not stacked:
            for index in range(1, len(rows)):
                self.chart.create_line(
                    index * groupWidth, top + (bottom - top) * 0.1,
                    index * groupWidth, bottom - (bottom - top) * 0.1,
                    fill="#dddddd", width=2, tags=("month-separator",))
        self.drawExpenseCategoryRows(
            rows, categories, segments, stacked, barWidth, slotWidth,
            groupWidth, top, bottom, maximum, minimum, budgetSummaries)


    def color(self, category, index):
        if category == "Saved":
            return "#4875c1"
        if self.groupSmall.get() and category == self.smallGroupName:
            return "#b7b7b7"
        if category in self.categoryColors: return self.categoryColors[category]
        if isinstance(category, str) and self.categoryColors: return stableCategoryColor(category)
        return categoryColor(index)

from bindClassMixins import bindClassMixins
bindClassMixins(ExpenseCategoryChartActions4Mixin, globals())
