import tkinter as tk
from tkinter import font, ttk
from weakref import WeakSet
from createResponsiveToolbar import createResponsiveToolbar
from filterColumn import ColumnFilter
from formatCountSummary import formatCountSummary
from filterTable import (
    boldIncomeRows, getSortKey, getTableVisualization, stripeRows)
from formatAmount import formatAmount
from parseBankAmount import parseBankAmount
from parseBankDate import parseBankDate
from selectColumns import selectColumns
from tableFilterState import TABLE_FILTERS, VISUALIZED_TABLES

def stripeRows(table):
    from filterTable import stripeRows as render
    return render(table)

def boldIncomeRows(table):
    from filterTable import boldIncomeRows as render
    return render(table)


class TableFilterActions3Mixin:
    def applyVisualization(self):
        self.fitted = False
        self.fittedWidth = None
        self.applyCategoryRowColors()
        stripeRows(self.table)
        self.fitWhenMapped()

    def applyCategoryRowColors(self):
        if not self.categoryColumn or self.categoryColumn not in self.table["columns"]: return
        visualization = getTableVisualization(self.table)
        useText, useCell = visualization["categoryText"], visualization["categoryCells"]
        configured = set()
        for item in self.items:
            currentTags = tuple(self.table.item(item, "tags"))
            tags = tuple(tag for tag in currentTags
                         if not tag.startswith("__category_row_") and not tag.startswith("__stripe"))
            category = str(self.table.set(item, self.categoryColumn)).strip()
            color = self.categoryColors.get(category)
            noCategoryColors = getattr(
                self.table, "_noCategoryColors", False)
            if color and (useText or useCell) and not noCategoryColors:
                tag = f"__category_row_{int(useCell)}_{color[1:]}"
                background = color if useCell else ""
                foreground = "white" if useCell else color
                if tag not in configured:
                    self.table.tag_configure(tag, background=background, foreground=foreground)
                    configured.add(tag)
                tags += (tag,)
            if currentTags != tags: self.table.item(item, tags=tags)

    def load(self):
        self.parsedAmounts.clear()
        self.items = list(self.table.get_children())
        self.revision += 1
        columns = self.table["columns"]
        if self.sortColumn not in columns: self.sortColumn = None
        self.columnFilters = {column: values for column, values in self.columnFilters.items() if column in columns}
        for column in columns:
            title = self.table.heading(column, "text")
            if title != self.rendered.get(column): self.titles[column] = title
            self.updateHeading(column)
        if self.sortColumn is not None:
            self.sortItems()
        self.apply()
        self.fitWhenMapped()

    def updateHeading(self, column):
        title = self.titles[column]
        self.rendered[column] = f"{title} {'*' if column in self.columnFilters else ''}▾"
        self.table.heading(column, text=self.rendered[column], command=lambda: self.sort(column))

    def headingColumn(self, event):
        if self.table.identify_region(event.x, event.y) != "heading": return None
        return self.table.column(self.table.identify_column(event.x), "id")

    def cancelHeading(self):
        if self.pendingHeading is not None:
            self.table.after_cancel(self.pendingHeading)
            self.pendingHeading = None

    def destroy(self, event):
        if event.widget is not self.table: return
        TABLE_FILTERS.discard(self)
        VISUALIZED_TABLES.discard(self.table)
        self.cancelHeading()
        if self.pendingFit is not None: self.table.after_cancel(self.pendingFit)
        if self.selectionPending is not None: self.table.after_cancel(self.selectionPending)
        for border in self.selectionBorders: border.destroy()

    def fitWhenMapped(self, event=None):
        width = self.table.winfo_width()
        autoFit = getTableVisualization(self.table)["autoFitColumns"]
        enabled = autoFit == "on" or (autoFit == "auto" and self.autoFitToWindow)
        if not enabled or (self.fitted and width == self.fittedWidth):
            return
        if self.pendingFit is not None or not self.table.winfo_ismapped() or not self.table["columns"]: return
        self.pendingFit = self.table.after_idle(self.fitColumns)

    def fitColumns(self):
        self.pendingFit = None
        if not self.table.winfo_ismapped(): return
        self.fittedWidth = self.table.winfo_width()
        columns = self.table["displaycolumns"]
        if columns == ("#all",): columns = self.table["columns"]
        widths = [self.table.column(column, "width") for column in columns]
        minimums = [self.table.column(column, "minwidth") for column in columns]
        available = max(0, self.table.winfo_width() - 2)
        self.fitted = True
        if sum(widths) <= available:
            extra = available - sum(widths)
            quotient, remainder = divmod(extra, len(columns)) if columns else (0, 0)
            for index, (column, width) in enumerate(zip(columns, widths)):
                self.table.column(column, width=width + quotient + (index < remainder))
            return
        extra = sum(width - minimum for width, minimum in zip(widths, minimums))
        target = max(0, available - sum(minimums))
        if not extra: return
        used = allocated = 0
        for column, width, minimum in zip(columns, widths, minimums):
            used += width - minimum
            nextAllocated = target * used // extra
            self.table.column(column, width=minimum + nextAllocated - allocated)
            allocated = nextAllocated

    def clickHeading(self, event):
        column = self.headingColumn(event)
        if column is None:
            if self.table.identify_region(event.x, event.y) == "cell" and self.selectedCells:
                self.selectedCells.clear()
                self.updateSelectionSummary()
                self.scheduleSelection()
            return
        self.cancelHeading()
        self.pendingHeading = self.table.after(350, lambda: self.sortHeading(column))
        return "break"

    def sortHeading(self, column):
        self.pendingHeading = None
        self.sort(column)

    def openHeading(self, column):
        self.pendingHeading = None
        ColumnFilter(self, column)

    def doubleClickHeading(self, event):
        column = self.headingColumn(event)
        if column is None: return
        self.cancelHeading()
        self.openHeading(column)
        return "break"

    def getSortKey(self, value):
        return getSortKey(value)

    def setColumnFilter(self, column, selected, start=None, end=None):
        filters = dict(self.columnFilters)
        if selected is None and start is None and end is None:
            filters.pop(column, None)
        else:
            filters[column] = (selected, start, end)
        if hasattr(self, "saveViewFilters") and not self.saveViewFilters(filters): return False
        self.columnFilters = filters
        self.updateHeading(column)
        self.apply()
        return True

    def sort(self, column, descending=None):
        nextDescending = (not self.descending if self.sortColumn == column else False) if descending is None else descending
        if hasattr(self, "saveViewSort") and not self.saveViewSort(column, nextDescending): return False
        self.descending = nextDescending
        self.sortColumn = column
        self.sortItems()
        self.apply()
        return True
