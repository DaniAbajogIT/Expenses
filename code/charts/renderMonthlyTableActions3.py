import tkinter as tk
from datetime import date
from tkinter import font, messagebox, ttk
from cardRefund import isCardRefund
from createChartControls import createTabToolbar
from drawChartLegend import drawChartLegend
from formatAmount import formatAmount, formatWholeAmount
from filterTable import TableFilter, stripeRows
from highlightBudgetCells import BudgetHighlights
from chartTooltip import bindChartTooltip
from monthlyPeriod import movementMonthKey
from showExpenseCategories import (
    SUPERCATEGORIES, SUPER_RATES, categoryLabel, drawMonthCheck,
    selectChartMonth, supercategoryLabel, supercategoryRows)
from renderMonthlyChartActions1 import MonthlyChartActions1Mixin
from renderMonthlyChartActions2 import MonthlyChartActions2Mixin


class MonthlyTotalsTableActions3Mixin:
    def render(self):
        self.rowKinds.clear()
        self.summaryRowKinds.clear()
        self.categoryRowIds.clear()
        self.columnKinds.clear()
        self.rowSelectionAnchor = None
        fixedItems = [item for item in self.tableFilter.items if self.fixedColumn.exists(item)]
        if fixedItems: self.fixedColumn.delete(*fixedItems)
        self.tableFilter.clear()
        error = self.error or (self.categoryError if self.showCategories.get() else None)
        self.message.set(error or ("No income or expenses." if not self.rows else ""))
        if error: self.messageLabel.pack(anchor="w", before=self.table.master)
        else: self.messageLabel.pack_forget()
        if not error and not self.rows:
            options = {"side": "left", "padx": (6, 0)}
            if self.periodSummaryLabel is not None: options["before"] = self.periodSummaryLabel
            self.emptyMessageLabel.pack(**options)
        else:
            self.emptyMessageLabel.pack_forget()
        following = (self.emptyMessageLabel if not error and not self.rows
                     else self.periodSummaryLabel if self.periodSummary.get() else None)
        if following is None: self.summarySeparator.pack_forget()
        else: self.summarySeparator.pack(side="left", padx=(8, 0), before=following)
        detailCategories = (
            self.categories if self.showCategories.get() else [])
        categories = [*SUPERCATEGORIES, *detailCategories]
        summaries = [(name, title) for name, title in
                     (("profit", "Profit"), ("income", "Income"), ("expenses", "Expenses"))
                     if name not in self.disabledSummaryKinds]
        columns = ("month", *(name for name, _ in summaries)) + tuple(
            f"category{index}" for index in range(len(categories)))
        periodTitle = "Month" if self.groupUnit.get() == "Months" and self.groupCount == 1 else "Period"
        titles = [periodTitle, *(title for _, title in summaries)] + [
            supercategoryLabel(category)
            if category in SUPERCATEGORIES
            else categoryLabel(category, categories)
            for category in categories]
        rows = []
        compactSupercategories = (
            self.winfo_screenwidth() <= 1440)
        for month, income, expenses in sorted(self.rows, key=lambda row: row[0], reverse=self.monthDescending):
            values = self.categoryRows.get(month, {})
            fullMonthIncome = self.fullMonthIncome.get(month, income)
            grouped = dict(next((
                grouped for label, grouped in supercategoryRows(
                    [(month, values)], self.categoryTypes,
                    self.categoryMerges, {month: fullMonthIncome})
                if label == month), {}))
            displayValues = {**values, **grouped}
            summaryValues = {
                "profit": formatAmount(income - expenses),
                "income": formatAmount(income),
                "expenses": formatAmount(expenses),
            }
            rows.append((month, *(summaryValues[name] for name, _ in summaries),
                         *((
                            (
                                f"{round(displayValues.get(category, 0) * 100 / fullMonthIncome) if fullMonthIncome else 0}%"
                                + ("" if compactSupercategories else
                                   f" ({formatWholeAmount(displayValues.get(category, 0))})"))
                            if category in SUPERCATEGORIES
                            else formatAmount(displayValues.get(category, 0)))
                           for category in categories)))
        if not self.monthsInRows.get():
            columns = ("item",) + tuple(f"month{index}" for index in range(len(rows)))
            headings = ["Item"] + [row[0] for row in rows]
            displayedRows = [(title, *(row[index] for row in rows)) for index, title in enumerate(titles[1:], 1)] if rows else []
            for column, month in zip(columns[1:], (row[0] for row in rows)):
                self.columnKinds[column] = month
        else:
            headings = titles
            displayedRows = rows
            for column, category in zip(
                    columns[len(summaries) + 1:], categories):
                self.columnKinds[column] = category
        self.renderMonthlyRows(
            rows, categories, summaries, columns, headings,
            displayedRows, periodTitle)

    def renderMonthlyRows(
            self, rows, categories, summaries, columns, headings,
            displayedRows, periodTitle):
        fixedWidth = 110
        if self.monthsInRows.get() and periodTitle == "Period":
            fixedWidth = max(110, min(220, max((len(row[0]) for row in rows), default=0) * 7 + 18))
        self.fixedColumn.column("fixed", width=fixedWidth)
        self.table.configure(displaycolumns=("#all",))
        self.table.configure(columns=columns, displaycolumns=columns[1:])
        for index, (column, title) in enumerate(zip(columns, headings)):
            if column in self.tableFilter.titles and self.tableFilter.titles[column] != title:
                self.tableFilter.columnFilters.pop(column, None)
                if self.tableFilter.sortColumn == column: self.tableFilter.sortColumn = None
            self.table.heading(column, text=title)
            textWidth = max(0, *(len(str(row[index])) for row in displayedRows)) if displayedRows else 0
            maxWidth = 220 if not self.monthsInRows.get() and periodTitle == "Period" else 150
            width = max(78, min(maxWidth, max(len(title), textWidth) * 7 + 18))
            self.table.column(column, width=width, minwidth=70, stretch=False, anchor="w")
        for index, row in enumerate(displayedRows):
            self.fixedColumn.insert("", "end", iid=str(index), values=(row[0],))
            self.table.insert("", "end", iid=str(index), values=row)
            if self.monthsInRows.get():
                self.rowKinds[str(index)] = row[0]
            elif index >= len(summaries):
                self.rowKinds[str(index)] = categories[index - len(summaries)]
                self.categoryRowIds.add(str(index))
            else:
                self.rowKinds[str(index)] = None
                self.summaryRowKinds[str(index)] = summaries[index][0]
        self.tableFilter.autoFitToWindow = len(rows) > 4 or len(categories) > 4
        self.tableFilter.fitted = not self.tableFilter.autoFitToWindow
        self.tableFilter.fittedWidth = None
        if hasattr(self, "restoreViewFilters"): self.restoreViewFilters()
        self.tableFilter.load()
        self.budgetHighlights.redraw()

    def budgetCellDetails(self, item, column):
        if self.monthsInRows.get():
            if item not in self.rowKinds: return None
            period = self.rowKinds[item]
            if column in self.columnKinds:
                category = self.columnKinds[column]
                return (
                    self.budgetCategorySpent(period, category),
                    self.budgetLimits.get((period, category)))
            if column != "expenses": return None
        else:
            if column not in self.columnKinds: return None
            period = self.columnKinds[column]
            if item in self.categoryRowIds:
                category = self.rowKinds[item]
                return (
                    self.budgetCategorySpent(period, category),
                    self.budgetLimits.get((period, category)))
            if self.summaryRowKinds.get(item) != "expenses": return None
        spent = next((expenses for label, _, expenses in self.rows if label == period), 0)
        limits = [limit for (label, _), limit in self.budgetLimits.items() if label == period]
        missing = any(amount > 0 and (period, category) not in self.budgetLimits
                      for category, amount in self.categoryRows.get(period, {}).items())
        return spent, sum(limits) if limits and not missing else None

    def budgetCategorySpent(self, period, category):
        values = self.categoryRows.get(period, {})
        if category not in SUPERCATEGORIES: return values.get(category, 0)
        income = next(
            (income for month, income, _ in self.rows if month == period),
            0)
        income = self.fullMonthIncome.get(period, income)
        grouped = dict(supercategoryRows(
            [(period, values)], self.categoryTypes,
            self.categoryMerges, {period: income}))
        return grouped[period][category]

    def selectCategoryCell(self, event):
        if self.table.identify_region(event.x, event.y) != "cell": return
        item = self.table.identify_row(event.y)
        column = self.table.column(self.table.identify_column(event.x), "id")
        if not item: return
        if self.monthsInRows.get():
            if item not in self.rowKinds or column not in self.columnKinds: return
            month = self.rowKinds.get(item)
            category = self.columnKinds.get(column)
        else:
            if item not in self.categoryRowIds or column not in self.columnKinds: return
            category = self.rowKinds.get(item)
            month = self.columnKinds.get(column)
        if month is None: return
        if self.onCategoryMovements is not None:
            self.onCategoryMovements(
                month, categoryLabel(category, self.categories), {category})
        return "break"
