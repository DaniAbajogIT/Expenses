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
    categoryLabel, findSmallCategoryMembers, groupSmallCategories)
from calculateExpenseSupercategories import (
    SUPERCATEGORIES, supercategoryLabel, supercategoryRows)


class ExpenseCategoryChartActions2Mixin:
    def changeCategoryMode(self):
        self.savedMode.set(False)
        self.categoryViewMode.set(
            "supercategories" if self.supercategoryMode.get()
            else "categories")
        self.applyCategoryViewMode()

    def toggleSavedMode(self):
        if self.savedMode.get():
            self.supercategoryMode.set(False)
            self.categoryViewMode.set("saved")
        else:
            self.categoryViewMode.set("categories")
        self.applyCategoryViewMode()

    def applyCategoryViewMode(self):
        mode = self.categoryViewMode.get()
        self.supercategoryMode.set(mode == "supercategories")
        if self.renderedSupercategoryMode:
            self.supercategoryAxisMaximumOverride = self.axisMaximumOverride
        else:
            self.categoryAxisMaximumOverride = self.axisMaximumOverride
        self.renderedSupercategoryMode = self.supercategoryMode.get()
        self.axisMaximumOverride = (
            self.supercategoryAxisMaximumOverride
            if self.renderedSupercategoryMode
            else self.categoryAxisMaximumOverride)
        self.updateChart(notify=False)

    def setRows(
            self, rows, categories, error=None, categoryColors=None,
            availableCategories=None, categoryTypes=None,
            categoryMerges=None, monthIncome=None):
        orderedRows = sorted(rows, key=lambda row: row[0], reverse=self.dateDescending)
        if [month for month, _ in orderedRows] != [month for month, _ in self.rows]:
            self.resetChartScroll = True
        self.rows = orderedRows
        self.activeCategories = categories
        self.categories = availableCategories if availableCategories is not None else categories
        self.categoryTypes = categoryTypes or self.categoryTypes
        self.categoryMerges = (
            categoryMerges or self.categoryMerges)
        self.monthIncome = monthIncome or self.monthIncome
        if categoryColors is not None: self.categoryColors = categoryColors
        self.error = error
        self.updateChart(notify=False)

    def updateChart(self, notify=True):
        self.renderedMode = self.mode.get()
        previousCategories = self.renderedLegendCategories
        rows = self.rows
        if self.supercategoryMode.get():
            rows = []
            self.supercategoryAmounts = dict(
                supercategoryRows(
                    self.rows, self.categoryTypes,
                    self.categoryMerges, self.monthIncome))
            for month, values in self.supercategoryAmounts.items():
                income = self.monthIncome.get(month, 0)
                rows.append((
                    month,
                    {
                        name: amount * 100 / income
                        if income else 0
                        for name, amount in values.items()}))
            activeCategories = (
                ["Saved"] if self.categoryViewMode.get() == "saved"
                else list(SUPERCATEGORIES))
        elif self.categoryViewMode.get() == "saved":
            savedByMonth = dict(supercategoryRows(
                self.rows, self.categoryTypes,
                self.categoryMerges, self.monthIncome))
            rows = [
                (month, {
                    **values,
                    "Saved": savedByMonth.get(month, {}).get(
                        "Saved", 0)})
                for month, values in self.rows]
        activeCategories = list(self.activeCategories)
        if self.categoryViewMode.get() == "saved":
            activeCategories.append("Saved")
        if self.supercategoryMode.get():
            activeCategories = (
                list(SUPERCATEGORIES))
        if self.showBudget.get() and not self.supercategoryMode.get():
            activeCategories.extend(category for category in self.budgetCategories
                                    if category not in activeCategories and category not in self.disabledCategories)
            valuesByMonth = dict(rows)
            rows = [(month, valuesByMonth.get(month, {}))
                    for month in sorted(set(valuesByMonth).union(self.budgetMonths), reverse=self.dateDescending)]
        if self.groupSmall.get() and not self.supercategoryMode.get():
            groupCategories = (
                [category for category in activeCategories
                 if category != "Saved"]
                if self.categoryViewMode.get() == "saved"
                else activeCategories)
            (self.displayRows, self.displayCategories,
             self.smallCategoryMembers, self.smallGroupName
             ) = groupSmallCategories(
                rows, groupCategories, self.smallPercentage, includeMembers=True,
                budgetLimits=self.budgetLimits if self.showBudget.get() else None)
            if self.categoryViewMode.get() == "saved":
                saved = dict(rows)
                self.displayRows = [
                    (month, {**values, "Saved": saved[month].get("Saved", 0)})
                    for month, values in self.displayRows]
                self.displayCategories.append("Saved")
        else:
            self.displayRows, self.displayCategories = rows, activeCategories
            self.smallCategoryMembers = (
                {} if self.supercategoryMode.get()
                else findSmallCategoryMembers(
                    rows, activeCategories, self.smallPercentage))
            self.smallGroupName = "Other (small)"
        categories = self.legendCategories()
        self.renderedLegendCategories = categories
        self.drawLegend()
        self.drawChart()
        if notify and categories != previousCategories and self.onLegendOrderChange is not None:
            self.onLegendOrderChange()

    def drawLegend(self, event=None):
        categories = self.renderedLegendCategories
        drawChartLegend(self.legend, [
            (supercategoryLabel(category)
             if self.supercategoryMode.get()
             else categoryLabel(category, self.categories),
             self.color(category, index),
             category in self.disabledCategories)
            for index, category in enumerate(categories)])

    def chartCategories(self):
        if self.supercategoryMode.get():
            return list(SUPERCATEGORIES)
        if self.categoryOrder is not None:
            order = {category: index for index, category in enumerate(self.categoryOrder)}
            return sorted(self.displayCategories, key=lambda category: order.get(category, len(order)))
        if not self.fixedCategoryOrder.get(): return self.displayCategories
        count = len(self.displayRows) or 1
        return sorted(self.displayCategories,
                      key=lambda category: (-sum(values.get(category, 0) for _, values in self.displayRows) / count,
                                            categoryLabel(category, self.displayCategories).casefold()))

    def legendCategories(self):
        if self.supercategoryMode.get():
            return self.chartCategories()
        categories = list(self.chartCategories())
        hidden = [category for category in self.categories if category not in self.displayCategories]
        if self.showBudget.get():
            hidden.extend(category for category in self.budgetCategories
                          if category not in self.displayCategories and category not in hidden)
        if self.categoryOrder is not None:
            order = {category: index for index, category in enumerate(self.categoryOrder)}
            return sorted(categories + hidden, key=lambda category: order.get(category, len(order)))
        if self.fixedCategoryOrder.get():
            count = len(self.rows) or 1
            hidden.sort(key=lambda category: (
                -sum(values.get(category, 0) for _, values in self.rows) / count,
                categoryLabel(category, self.categories).casefold()))
        categories.extend(hidden)
        return categories

    def toggleLegendCategory(self, event):
        x, y = self.legend.canvasx(event.x), self.legend.canvasy(event.y)
        for item in reversed(self.legend.find_overlapping(x, y, x, y)):
            index = next((int(tag.split(":", 1)[1]) for tag in self.legend.gettags(item)
                          if tag.startswith("legend-category:")), None)
            if index is None: continue
            category = self.legendCategories()[index]
            if category not in self.categoryColors: return "break"
            self.setCategoryVisibility(category)
            return "break"

    def openCategoryToggleMenu(self, category, x, y):
        menu = tk.Menu(self.legend, tearoff=False)
        menu.add_command(
            label="Activate" if category in self.disabledCategories else "Deactivate",
            command=lambda: self.setCategoryVisibility(category))
        menu.post(x, y)

    def setCategoryVisibility(self, category):
        if category in self.disabledCategories: self.disabledCategories.remove(category)
        else: self.disabledCategories.add(category)
        if self.onCategoryToggle is not None: self.onCategoryToggle()
        self.updateChart()
        return "break"

    def applySmallPercentage(self, event=None):
        percentage = readChartPercentage(self, self.smallPercentageText, self.smallPercentage)
        if percentage is None: return
        if hasattr(self, "saveViewPercentage") and not self.saveViewPercentage(percentage):
            self.smallPercentageText.set(str(self.smallPercentage))
            return
        self.smallPercentage = percentage
        self.smallPercentageText.set(str(percentage))
        self.updateChart()

    def resetAxisMaximum(self):
        if (not self.supercategoryMode.get()
                and hasattr(self, "saveViewAxis")
                and not self.saveViewAxis(None)): return
        self.axisMaximumOverride = None
        if self.supercategoryMode.get():
            self.supercategoryAxisMaximumOverride = None
        else:
            self.categoryAxisMaximumOverride = None
        self.axisMaximumEntry.place_forget()
        self.axisAutoButton.place_forget()
        self.axisMaximumText.set("")
        self.drawChart()
