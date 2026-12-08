import tkinter as tk
from tkinter import font, ttk
from weakref import WeakSet
from createResponsiveToolbar import createResponsiveToolbar
from filterColumn import ColumnFilter
from formatCountSummary import formatCountSummary
from filterTable import (
    formatItemSummary, formatSelectionSummary, stripeRows)
from formatAmount import formatAmount
from parseBankAmount import parseBankAmount
from parseBankDate import parseBankDate
from selectColumns import selectColumns


def formatSelectionSummary(
        selected, amount=None, excluded=0, short=False):
    text = formatCountSummary((
        ("Selected", selected),
        ("Excluded", excluded or None)))
    if amount is not None:
        text += f"  |  Sum: {formatAmount(amount)}"
    return text


def formatItemSummary(items, shown=None):
    return formatCountSummary((
        ("Items", items),
        ("Shown", shown)))


def stripeRows(table):
    from filterTable import stripeRows as render
    return render(table)


class TableFilterActions2Mixin:
    def clearCellSelection(self, event=None):
        self.selectedCells.clear()
        if self.selectionPending is not None:
            self.table.after_cancel(self.selectionPending)
            self.selectionPending = None
        for border in self.selectionBorders: border.place_forget()
        self.updateSelectionSummary()

    def hideCellSelection(self, event=None):
        self.selectedCells.clear()
        if self.selectionPending is not None:
            self.table.after_cancel(self.selectionPending)
            self.selectionPending = None
        for border in self.selectionBorders: border.place_forget()
        self.updateSelectionSummary()

    def drawSelection(self):
        self.selectionPending = None
        for border in self.selectionBorders: border.place_forget()
        if not self.table.winfo_ismapped(): return
        rectangles = []
        visible = set(self.table.get_children())
        first = self.table["columns"][0] if self.table["columns"] else None
        for item, column in self.selectedCells:
            if item not in visible: continue
            table = self.fixedSelectionTable if self.fixedSelectionTable is not None and column == first else self.table
            bounds = table.bbox(item, "fixed" if table is self.fixedSelectionTable else column)
            if bounds: rectangles.append((table, bounds))
        while len(self.selectionBorders) < len(rectangles) * 4:
            self.selectionBorders.append(tk.Frame(self.table.winfo_toplevel(), background="#0066cc", borderwidth=0))
        for index, (table, (x, y, width, height)) in enumerate(rectangles):
            root = table.winfo_toplevel()
            x += table.winfo_rootx() - root.winfo_rootx()
            y += table.winfo_rooty() - root.winfo_rooty()
            for border, geometry in zip(self.selectionBorders[index * 4:index * 4 + 4],
                                        ((x, y, width, 2), (x, y + height - 2, width, 2),
                                         (x, y, 2, height), (x + width - 2, y, 2, height))):
                border.place(x=geometry[0], y=geometry[1], width=geometry[2], height=geometry[3])

    def updateSelectionSummary(self, event=None):
        visible = set(self.table.get_children()) - self.pinnedItems
        selected = tuple(item for item in self.table.selection() if item in visible)
        cells = {(item, column) for item, column in self.selectedCells if item in visible}
        selectedCount = len(cells) if cells else len(selected)
        amountColumn = self.amountColumn()
        tableText = formatCountSummary((("Items", len(visible)),))
        if amountColumn in self.table["columns"]:
            tableTotal = invalidTableValues = 0
            for item in visible:
                try:
                    tableTotal += self.signedTableAmount(item, amountColumn)
                except ValueError:
                    invalidTableValues += 1
            if invalidTableValues:
                tableText = formatCountSummary((
                    ("Items", len(visible)),
                    ("Excluded", invalidTableValues)))
            tableText += f"  |  Sum: {formatAmount(tableTotal)}"
        if not selected and not cells:
            selectedText = formatSelectionSummary(0, 0)
            self.selectedSummary.set(selectedText)
            self.selectionSummary.set(f"{tableText}  |  {selectedText}")
            self.updateCompactSummary(
                len(visible), selectedCount, 0
                if amountColumn in self.table["columns"] else None)
            return
        if not cells:
            column = self.amountColumn()
            if self.sumAllColumns:
                cells = {(item, valueColumn) for item in selected for valueColumn in self.table["columns"]}
            elif column not in self.table["columns"]:
                selectedText = formatCountSummary((
                    ("Selected", len(selected)),))
                self.selectedSummary.set(selectedText)
                self.selectionSummary.set(f"{tableText}  |  {selectedText}")
                self.updateCompactSummary(
                    len(visible), selectedCount)
                return
            else:
                cells = {(item, column) for item in selected}
        total = excluded = 0
        for item, column in cells:
            try:
                total += self.signedTableAmount(item, column)
            except ValueError:
                excluded += 1
        count = len(cells) if self.selectedCells else len(selected)
        selectedText = formatSelectionSummary(
            count, total, excluded)
        self.selectedSummary.set(selectedText)
        self.selectionSummary.set(f"{tableText}  |  {selectedText}")
        self.updateCompactSummary(
            len(visible), count, total, excluded)

    def updateCompactSummary(
            self, shown, selected, amount=None, excluded=0):
        total = (
            self.totalItemCount()
            if self.totalItemCount is not None else shown)
        compact = (
            formatItemSummary(total, shown)
            if self.compactShowItems else "")
        if compact: compact += "  |  "
        self.compactSummary.set(
            compact + formatSelectionSummary(
                selected, amount, excluded, short=True))

    def signedTableAmount(self, item, column):
        value = self.parsedAmount(item, column)
        if "type" not in self.table["columns"]: return value
        movementType = str(self.table.set(item, "type")).strip().casefold()
        if movementType in ("gasto", "expense", "expenses", "refund"): return -abs(value)
        if movementType in ("ingreso", "income"): return abs(value)
        return value

    def parsedAmount(self, item, column):
        key = (item, column)
        if key not in self.parsedAmounts:
            try:
                value = parseBankAmount(str(self.table.set(item, column)))
            except ValueError:
                value = None
            self.parsedAmounts[key] = value
        if self.parsedAmounts[key] is None:
            raise ValueError("Invalid amount")
        return self.parsedAmounts[key]

    def showSummary(self, parent):
        label = ttk.Label(parent, textvariable=self.summary)
        label.pack(side="bottom", fill="x", pady=(4, 0))
        self.updateSummary()
        return label

    def clear(self, notify=True):
        self.parsedAmounts.clear()
        self.cancelHeading()
        self.selectedCells.clear()
        if self.items: self.table.delete(*self.items)
        self.items = []
        self.revision += 1
        stripeRows(self.table)
        if not notify: return
        self.updateSummary()
        if self.onChange is not None: self.onChange()

    def setCategoryRowColors(self, colors, column="category"):
        self.categoryColors = colors
        self.categoryColumn = column
        self.applyCategoryRowColors()
        stripeRows(self.table)
