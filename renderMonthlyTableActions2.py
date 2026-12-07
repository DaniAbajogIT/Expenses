import tkinter as tk
from datetime import date
from tkinter import font, messagebox, ttk
from cardRefund import isCardRefund
from createChartControls import createTabToolbar
from drawChartLegend import drawChartLegend
from formatAmount import formatAmount
from filterTable import TableFilter, stripeRows
from highlightBudgetCells import BudgetHighlights
from chartTooltip import bindChartTooltip
from monthlyPeriod import movementMonthKey
from showExpenseCategories import (
    SUPERCATEGORIES, SUPER_RATES, categoryLabel, drawMonthCheck,
    selectChartMonth, supercategoryLabel, supercategoryRows)
from renderMonthlyChartActions1 import MonthlyChartActions1Mixin
from renderMonthlyChartActions2 import MonthlyChartActions2Mixin


class MonthlyTotalsTableActions2Mixin:
    def setRows(self, rows, error=None):
        self.rows = rows
        self.error = error
        self.render()

    def setCategories(self, rows, categories, error=None):
        self.categoryRows = dict(rows)
        self.categories = categories
        self.categoryError = error
        self.render()

    def setDisabledSummaryKinds(self, kinds):
        self.disabledSummaryKinds = set(kinds)
        self.render()

    def filterFirstColumn(self, event):
        if self.fixedColumn.identify_region(event.x, event.y) != "heading": return
        self.tableFilter.cancelHeading()
        column = self.table["columns"][0]
        self.tableFilter.openHeading(column)
        return "break"

    def selectRow(self, event):
        if self.fixedColumn.identify_region(event.x, event.y) != "cell": return
        item = self.fixedColumn.identify_row(event.y)
        if not item or not self.table.exists(item): return
        items = list(self.table.get_children())
        state = event.state if isinstance(getattr(event, "state", 0), int) else 0
        if state & 0x0001 and self.rowSelectionAnchor in items:
            start, end = sorted((items.index(self.rowSelectionAnchor), items.index(item)))
            selection = items[start:end + 1]
        else:
            self.rowSelectionAnchor = item
            selection = [item]
        self.table.selection_set(selection)
        self.fixedColumn.selection_set(selection)
        self.tableFilter.selectedCells.clear()
        self.table.see(item)
        self.tableFilter.updateSelectionSummary()
        self.tableFilter.scheduleSelection()
        self.budgetHighlights.schedule()
        return "break"

    def syncRowSelection(self, event=None):
        selected = self.table.selection()
        if selected: self.fixedColumn.selection_set(*selected)
        else: self.fixedColumn.selection_remove(*self.fixedColumn.selection())

    def sortFirstColumn(self, event):
        if self.fixedColumn.identify_region(event.x, event.y) != "heading": return
        self.tableFilter.cancelHeading()
        column = self.table["columns"][0]
        self.tableFilter.pendingHeading = self.table.after(
            350, lambda: self.finishSortFirstColumn(column))
        return "break"

    def finishSortFirstColumn(self, column):
        self.tableFilter.pendingHeading = None
        if column == "month" and self.tableFilter.sortColumn != column:
            self.tableFilter.sort(column, not self.monthDescending)
        else:
            self.tableFilter.sort(column)
        if column == "month": self.monthDescending = self.tableFilter.descending

    def syncFixedColumn(self):
        for item in self.fixedColumn.get_children(): self.fixedColumn.detach(item)
        for item in self.table.get_children():
            if self.fixedColumn.exists(item): self.fixedColumn.move(item, "", "end")
        columns = self.table["columns"]
        if columns and columns[0] in self.tableFilter.titles:
            column = columns[0]
            title = self.tableFilter.titles[column]
            if column == "month" and self.tableFilter.sortColumn in (None, column):
                title += " ↓" if self.monthDescending else " ↑"
            if column in self.tableFilter.columnFilters: title += " *"
            self.fixedColumn.heading("fixed", text=f"{title} ▾")
        stripeRows(self.fixedColumn)
        self.fixedColumn.yview_moveto(self.table.yview()[0])
        self.tableFilter.scheduleSelection()
