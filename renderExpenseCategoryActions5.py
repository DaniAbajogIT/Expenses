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
from showExpenseCategories import categoryLabel, selectChartMonth


class ExpenseCategoryChartActions5Mixin:
    def editLegendCategory(self, event):
        x, y = self.legend.canvasx(event.x), self.legend.canvasy(event.y)
        for item in reversed(self.legend.find_overlapping(x, y, x, y)):
            tags = self.legend.gettags(item)
            index = next((int(tag.split(":", 1)[1]) for tag in tags if tag.startswith("legend-category:")), None)
            if index is None: continue
            category = self.legendCategories()[index]
            if self.supercategoryMode.get(): return "break"
            if category not in self.categoryColors: return "break"
            if "legend-color" in tags and self.onCategoryColorEdit is not None:
                self.onCategoryColorEdit(category)
            elif event.state & 0x4 and self.onCategoryNameEdit is not None:
                self.onCategoryNameEdit(category)
            return "break"

    def activateLegendCategory(self, event):
        x, y = self.legend.canvasx(event.x), self.legend.canvasy(event.y)
        for item in reversed(self.legend.find_overlapping(x, y, x, y)):
            tags = self.legend.gettags(item)
            index = next((int(tag.split(":", 1)[1]) for tag in tags if tag.startswith("legend-category:")), None)
            if index is None: continue
            category = self.legendCategories()[index]
            if (category is not None
                    and self.supercategoryMode.get()):
                members = {
                    name for name, categoryType
                    in self.categoryTypes.items()
                    if categoryType == category}
                if ("legend-name" in tags
                        and self.onLegendMovements is not None):
                    self.onLegendMovements(category, members)
                return "break"
            if category is not None and category not in self.categoryColors: return "break"
            if "legend-checkbox" in tags:
                if category is not None: self.setCategoryVisibility(category)
                return "break"
            if "legend-name" in tags and self.onLegendMovements is not None and not event.state & 0x4:
                label = categoryLabel(category, self.displayCategories)
                members = {category} if category in self.categories else set(self.categories) - set(self.displayCategories)
                self.onLegendMovements(label, members)
            return "break"

    def barAt(self, event):
        x, y = self.chart.canvasx(event.x), self.chart.canvasy(event.y)
        return next((item for item in reversed(self.chart.find_overlapping(x, y, x, y)) if item in self.barDetails), None)

    def barLabelKey(self, month, category):
        return f"{month}|{category!r}"

    def setBarLabels(self, labels):
        self.barLabels = dict(labels)
        self.drawChart()

    def editBarLabel(self, event):
        bar = self.barAt(event)
        if bar is None: return
        label, _, month, category = self.barDetails[bar]
        key = self.barLabelKey(month, category)
        current = self.barLabels.get(key, "")
        value = simpledialog.askstring(
            "Chart label", f"Label for {label} · {month}:",
            initialvalue=current, parent=self.chart)
        if value is None: return "break"
        value = value.strip()
        if value: self.barLabels[key] = value
        else: self.barLabels.pop(key, None)
        if self.onBarLabel is not None: self.onBarLabel(dict(self.barLabels))
        self.drawChart()
        return "break"

    def showBarMenu(self, event):
        bar = self.barAt(event)
        if bar is None: return
        label, _, month, category = self.barDetails[bar]
        members = self.barMembers(month, category)
        menu = tk.Menu(self.chart, tearoff=False)
        menu.add_command(
            label="Assign label",
            command=lambda: self.editBarLabel(event))
        if self.onSplitMovements is not None:
            menu.add_separator()
            menu.add_command(
                label="Split in other SQL...",
                command=lambda: self.onSplitMovements(
                    month, label, members, "database"))
            menu.add_command(
                label="Split in category...",
                command=lambda: self.onSplitMovements(
                    month, label, members, "category"))
            menu.add_command(
                label="Split in categories...",
                command=lambda: self.onSplitMovements(
                    month, label, members, "categories"))
        menu.post(event.x_root, event.y_root)
        return "break"

    def activateChart(self, event):
        bar = self.barAt(event)
        if bar is None:
            return selectChartMonth(self.chart, event, self.onMonthMovements, self.onMonthToggled)
        self.showBarDetails(event)
        label, _, month, category = self.barDetails[bar]
        members = self.barMembers(month, category)
        if self.onCategorySelected is not None:
            chartLabel = self.barLabels.get(
                self.barLabelKey(month, category), "")
            self.onCategorySelected(month, label, members, chartLabel)
        return "break"

    def barMembers(self, month, category):
        if self.supercategoryMode.get():
            return {
                name for name, categoryType
                in self.categoryTypes.items()
                if categoryType == category}
        if category == self.smallGroupName:
            return set(self.smallCategoryMembers.get(month, ()))
        return {category}

    def groupedCategoryRows(self, month, members):
        values = next(
            (values for rowMonth, values in self.rows
             if rowMonth == month), {})
        total = sum(values.values())
        return sorted((
            (categoryLabel(category, self.categories),
             values.get(category, 0),
             values.get(category, 0) * 100 / total if total else 0)
            for category in members), key=lambda row: (
                -row[1], row[0].casefold()))
