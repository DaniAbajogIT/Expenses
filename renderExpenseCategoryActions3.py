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
from formatAmount import formatAmount, formatWholeAmount
from formatBudgetDetails import formatBudgetDetails
from parseBankAmount import parseBankAmount
from cardRefund import isCardRefund
from configureToolWindow import configureToolWindow
from monthlyPeriod import movementMonthKey
from calculateExpenseSupercategories import SUPER_RATES


class ExpenseCategoryChartActions3Mixin:
    def applyAxisMaximum(self, event=None):
        try:
            value = self.axisMaximumText.get().strip()
            cents = (
                float(value.removesuffix("%").strip().replace(",", "."))
                if self.supercategoryMode.get() and value
                else parseBankAmount(value) if value else None)
            if cents is not None and (cents <= 0 or self.supercategoryMode.get() and not math.isfinite(cents)):
                raise ValueError("The maximum must be positive and finite.")
        except ValueError:
            self.axisMaximumText.set(
                f"{self.axisMaximumOverride if self.axisMaximumOverride is not None else 100:g}%"
                if self.supercategoryMode.get() else
                formatAmount(self.axisMaximumOverride) if self.axisMaximumOverride is not None else "")
            messagebox.showerror(
                "Invalid axis maximum",
                ("Enter a positive percentage, or leave it empty for 100%."
                 if self.supercategoryMode.get() else
                 "Enter a positive amount, or leave it empty for automatic."),
                parent=self)
            return
        if (not self.supercategoryMode.get()
                and hasattr(self, "saveViewAxis")
                and not self.saveViewAxis(cents)):
            return
        self.axisMaximumOverride = cents
        if self.supercategoryMode.get():
            self.supercategoryAxisMaximumOverride = cents
        else:
            self.categoryAxisMaximumOverride = cents
        self.axisMaximumEntry.place_forget()
        self.axisAutoButton.place_forget()
        self.drawChart()

    def editAxisMaximum(self, event):
        if not self.axis.find_withtag("current"):
            return
        current = self.axis.find_closest(
            self.axis.canvasx(event.x), self.axis.canvasy(event.y))
        if not current or "axis-maximum" not in self.axis.gettags(current[0]):
            return
        self.axisMaximumEntry.place(
            x=2, y=1, width=max(70, self.axis.winfo_width() - 4), height=22)
        self.axisAutoButton.place(
            x=2, y=24, width=max(70, self.axis.winfo_width() - 4), height=22)
        self.axisMaximumEntry.focus_set()
        self.axisMaximumEntry.selection_range(0, "end")
        return "break"

    def editAxisLimit(self, event):
        if not self.axis.find_withtag("current"): return
        current = self.axis.find_closest(
            self.axis.canvasx(event.x),
            self.axis.canvasy(event.y))
        if not current: return
        tags = self.axis.gettags(current[0])
        if "axis-minimum" in tags:
            self.axisMinimumEntry.place(
                x=2, y=max(
                    1, self.axis.winfo_height() - 48),
                width=max(
                    70, self.axis.winfo_width() - 4),
                height=22)
            self.axisMinimumAutoButton.place(
                x=2, y=max(
                    24, self.axis.winfo_height() - 24),
                width=max(
                    70, self.axis.winfo_width() - 4),
                height=22)
            self.axisMinimumText.set(
                f"{self.axisMinimumOverride or 0:g}%"
                if self.supercategoryMode.get() else "0")
            self.axisMinimumEntry.focus_set()
            self.axisMinimumEntry.selection_range(0, "end")
            return "break"
        return self.editAxisMaximum(event)

    def applyAxisMinimum(self, event=None):
        value = self.axisMinimumText.get().strip()
        try:
            minimum = (
                float(value.removesuffix("%").strip())
                if value else None)
            if minimum is not None and minimum > 0:
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Invalid minimum",
                "Enter 0 or a negative percentage.",
                parent=self)
            return
        self.axisMinimumOverride = minimum
        self.axisMinimumEntry.place_forget()
        self.axisMinimumAutoButton.place_forget()
        self.drawChart()

    def resetAxisMinimum(self):
        self.axisMinimumOverride = None
        self.axisMinimumEntry.place_forget()
        self.axisMinimumAutoButton.place_forget()
        self.drawChart()

    def categoryBudget(self, month, category):
        if self.supercategoryMode.get():
            return SUPER_RATES.get(category)
        if self.groupSmall.get() and category == self.smallGroupName:
            members = self.smallCategoryMembers.get(month, set())
            limits = [self.budgetLimits.get((month, member)) for member in members]
            known = [limit for limit in limits if limit is not None]
            return sum(known) if known else None
        if self.groupSmall.get() and category in self.smallCategoryMembers.get(month, set()): return None
        return self.budgetLimits.get((month, category))

    def orderChartSegments(self, categories, month, values, stacked):
        ordered = list(enumerate(categories))
        if self.categoryOrder is None and not self.fixedCategoryOrder.get():
            ordered.sort(key=lambda entry: -values.get(entry[1], 0))
        if stacked and self.categoryOrder is None:
            small = self.smallCategoryMembers.get(month, set())
            ordered.sort(key=lambda entry:
                         entry[1] == self.smallGroupName if self.groupSmall.get()
                         else entry[1] in small)
        return ordered

    def rowChartSegments(self, categories, month, values, stacked):
        ordered = self.orderChartSegments(categories, month, values, stacked)
        if self.supercategoryMode.get(): ordered = list(enumerate(categories))
        if not stacked and not self.showBudget.get():
            return [
                (index, category) for index, category in ordered
                if values.get(category, 0) != 0]
        if not self.showBudget.get(): return ordered
        return [(index, category) for index, category in ordered
                if values.get(category, 0) > 0 or (self.categoryBudget(month, category) or 0) > 0]

    def chartAmountText(
            self, value, month=None, category=None):
        if self.supercategoryMode.get():
            amount = self.supercategoryAmounts.get(
                month, {}).get(category, 0)
            text = f"{round(value)}%"
            return (
                text
                if self.winfo_screenwidth() <= 1440
                else f"{text} ({formatWholeAmount(amount)})")
        return str((value + 50) // 100)
