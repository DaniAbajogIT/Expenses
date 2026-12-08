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
from showExpenseCategories import categoryLabel


class ExpenseCategoryChartActions6Mixin:
    def showGroupedCategoryDetails(
            self, month, category, members, event):
        window = tk.Toplevel(self.chart)
        configureToolWindow(
            window, f"{categoryLabel(category, self.categories)} · {month}",
            "520x320")
        window.transient(self.winfo_toplevel())
        frame = ttk.Frame(window, padding=10)
        frame.pack(fill="both", expand=True)
        table = ttk.Treeview(
            frame, columns=("category", "amount", "percentage"),
            show="headings")
        for column, title, width in (
                ("category", "Category", 250),
                ("amount", "Amount", 120),
                ("percentage", "Month", 80)):
            table.heading(column, text=title)
            table.column(column, width=width)
        table.pack(fill="both", expand=True)
        for index, (name, amount, percentage) in enumerate(
                self.groupedCategoryRows(month, members)):
            table.insert(
                "", "end", iid=str(index),
                values=(name, formatAmount(amount), f"{percentage:.1f}%"))
        ttk.Label(
            frame,
            text=f"Total: {formatAmount(sum(amount for _, amount, _ in self.groupedCategoryRows(month, members)))}"
        ).pack(anchor="w", pady=(6, 0))
        ttk.Button(
            frame, text="Close", command=window.destroy).pack(
                anchor="e", pady=(6, 0))
        return window

    def showBarDetails(self, event):
        bar = self.barAt(event)
        if bar is None and self.showBudget.get():
            x, y = self.chart.canvasx(event.x), self.chart.canvasy(event.y)
            matches = []
            for item in self.chart.find_withtag("budget-outline"):
                left, top, right, bottom = self.chart.coords(item)
                if left <= x <= right and top <= y <= bottom:
                    matches.append(((right - left) * (bottom - top), -item, item))
            if matches: bar = min(matches)[2]
        if bar is None:
            month = self.monthAt(event)
            if month is not None:
                self.showTooltip(
                    self.monthTooltipText(month), event)
                return
            self.hideBarDetails()
            return
        category, value, month, originalCategory = self.barDetails[bar]
        chartLabel = self.barLabels.get(self.barLabelKey(month, originalCategory), "")
        suffix = f"\n{chartLabel}" if chartLabel else ""
        if (originalCategory == "Saved"
                and self.categoryViewMode.get() == "saved"):
            income = self.monthIncome.get(month, 0)
            spent = income - value
            suffix += (
                f"\nIncome: {formatAmount(income)}"
                f"\nExpenses: {formatAmount(spent)}"
                f"\nSaved: {formatAmount(value)}")
        elif self.supercategoryMode.get():
            budget = self.categoryBudget(month, originalCategory)
            amount = self.supercategoryAmounts.get(
                month, {}).get(originalCategory, 0)
            remaining = (
                budget - value if budget is not None else None)
            suffix += (
                f"\n{('Saved' if originalCategory == 'Saved' else 'Spent')}: "
                f"{round(value)}% ({formatWholeAmount(amount)})"
                f"\nIdeal: {round(budget):.0f}%"
                f"\nRemaining: {round(remaining):.0f}%"
                if budget is not None else
                f"\n{('Saved' if originalCategory == 'Saved' else 'Spent')}: "
                f"{round(value)}% ({formatWholeAmount(amount)})")
        elif self.showBudget.get():
            budget = self.categoryBudget(month, originalCategory)
            partial = (budget is not None and originalCategory == self.smallGroupName
                       and any((month, member) not in self.budgetLimits
                               for member in self.barMembers(month, originalCategory)))
            suffix += f"\n{formatBudgetDetails(value, budget, partial)}"
        if originalCategory == self.smallGroupName:
            detailRows = self.groupedCategoryRows(
                month, self.barMembers(month, originalCategory))
            suffix += "\n" + "\n".join(
                f"{name}: {formatAmount(amount)} ({percentage:.1f}%)"
                for name, amount, percentage in detailRows)
        title = (
            category
            if self.showBudget.get() or self.supercategoryMode.get()
            else "Saved"
            if originalCategory == "Saved"
            else f"{category}: {formatAmount(value)}")
        self.showTooltip(f"{title}{suffix}", event)

    def monthAt(self, event):
        x = self.chart.canvasx(event.x)
        y = self.chart.canvasy(event.y)
        for item in reversed(
                self.chart.find_overlapping(x, y, x, y)):
            month = next((
                tag[6:]
                for tag in self.chart.gettags(item)
                if tag.startswith("month:")), None)
            if month is not None: return month
        return None

    def monthTooltipText(self, month):
        values = dict(self.displayRows).get(month, {})
        if self.supercategoryMode.get():
            amounts = self.supercategoryAmounts.get(month, {})
            lines = [month]
            for category in self.displayCategories:
                lines.append(
                    f"{category}: "
                    f"{round(values.get(category, 0))}% "
                    f"({formatWholeAmount(amounts.get(category, 0))})")
            expenses = sum(
                amount for category, amount in amounts.items()
                if category != "Saved")
            income = self.monthIncome.get(month, 0)
            lines.extend((
                f"Income: {formatAmount(income)}",
                f"Expenses: {formatAmount(expenses)}",
                f"Saved: {formatAmount(amounts.get(
                    'Saved', income - expenses))}"))
            return "\n".join(lines)
        original = dict(self.rows).get(month, {})
        spent = sum(original.values())
        income = self.monthIncome.get(month, 0)
        saved = income - spent
        lines = [
            month,
            f"Income: {formatAmount(income)}",
            f"Spent: {formatAmount(spent)}",
            f"Saved: {formatAmount(saved)}"]
        if not self.showBudget.get(): return "\n".join(lines)
        budgetCategories = [
            category for category in self.displayCategories
            if category != "Saved"]
        budgets = [
            self.categoryBudget(month, category)
            for category in budgetCategories]
        missing = any(
            values.get(category, 0) > 0 and budget is None
            for category, budget
            in zip(budgetCategories, budgets))
        if self.groupSmall.get() and self.smallGroupName in budgetCategories:
            missing = missing or any(
                original.get(member, 0) > 0 and (month, member) not in self.budgetLimits
                for member in self.barMembers(month, self.smallGroupName))
        if missing:
            lines.extend(("Budget: Not set", "Remaining: N/A", "Used: N/A"))
            return "\n".join(lines)
        budget = sum(value for value in budgets if value is not None)
        lines.extend((
            f"Budget: {formatAmount(round(budget))}",
            f"Remaining: {formatAmount(round(budget - spent))}",
            f"Used: {float(spent * 100 / budget):.1f}%"
            if budget else "Used: —"))
        return "\n".join(lines)
