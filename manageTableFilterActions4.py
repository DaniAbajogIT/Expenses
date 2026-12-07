import tkinter as tk
from tkinter import font, ttk
from weakref import WeakSet
from createResponsiveToolbar import createResponsiveToolbar
from filterColumn import ColumnFilter
from formatCountSummary import formatCountSummary
from filterTable import boldIncomeRows, getSortKey, stripeRows
from formatAmount import formatAmount
from parseBankAmount import parseBankAmount
from parseBankDate import parseBankDate
from selectColumns import selectColumns

def stripeRows(table):
    from filterTable import stripeRows as render
    return render(table)


class TableFilterActions4Mixin:
    def sortItems(self):
        column = self.sortColumn
        if column != self.dateColumn():
            self.items.sort(key=lambda item: getSortKey(self.table.set(item, column)), reverse=self.descending)
            return
        valid, invalid = [], []
        for item in self.items:
            try:
                valid.append((parseBankDate(str(self.table.set(item, column))), item))
            except ValueError:
                invalid.append(item)
        valid.sort(key=lambda entry: entry[0], reverse=self.descending)
        self.items = [item for _, item in valid] + invalid

    def apply(self, *args, notify=True):
        needle = self.text.get().strip().casefold()
        selected = set(self.table.selection())
        hidden = []
        for item in self.items:
            if item in self.pinnedItems: continue
            values = self.table.item(item, "values")
            matches = not needle or any(needle in str(value).casefold() for value in values)
            if matches:
                for column, (selectedValues, start, end) in self.columnFilters.items():
                    value = str(self.table.set(item, column))
                    if selectedValues is not None and value not in selectedValues:
                        matches = False
                        break
                    if start or end:
                        try:
                            date = parseBankDate(value)
                        except ValueError:
                            matches = False
                            break
                        if (start and date < start) or (end and date > end):
                            matches = False
                            break
            if matches:
                self.table.move(item, "", "end")
            else:
                self.table.detach(item)
                if item in selected: hidden.append(item)
        for item in self.items:
            if item in self.pinnedItems: self.table.move(item, "", "end")
        if hidden: self.table.selection_remove(*hidden)
        self.applyCategoryRowColors()
        stripeRows(self.table)
        boldIncomeRows(self.table)
        self.updateSummary()
        self.scheduleSelection()
        if notify and self.onChange is not None: self.onChange()

    def updateSummary(self):
        visible = self.table.get_children()
        column = self.amountColumn()
        if column not in self.table["columns"]:
            self.summary.set(
                f"Items: {len(visible)}  |  Sum: select an amount column")
            self.updateSelectionSummary()
            return
        total = empty = invalid = 0
        for item in visible:
            value = str(self.table.set(item, column)).strip()
            if not value:
                empty += 1
                continue
            try:
                total += self.parsedAmount(item, column)
            except ValueError:
                invalid += 1
        text = formatCountSummary((
            ("Items", len(visible)),
            ("Excluded", empty + invalid or None)))
        if empty or invalid:
            text += f" ({empty} empty, {invalid} invalid)"
        text += f"  |  Sum: {formatAmount(total)}"
        self.summary.set(text)
        self.updateSelectionSummary()
