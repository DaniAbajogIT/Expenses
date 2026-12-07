import tkinter as tk
from tkinter import font, ttk
from weakref import WeakSet
from createResponsiveToolbar import createResponsiveToolbar
from filterColumn import ColumnFilter
from formatCountSummary import formatCountSummary
from formatAmount import formatAmount
from parseBankAmount import parseBankAmount
from parseBankDate import parseBankDate
from selectColumns import selectColumns
from tableFilterState import TABLE_FILTERS


class TableFilterActions1Mixin:
    def __init__(self, parent, table, responsiveControls=False):
        self.table = table
        self.items = []
        self.pinnedItems = set()
        self.sortColumn = None
        self.descending = False
        self.columnFilters = {}
        self.titles = {}
        self.rendered = {}
        self.revision = 0
        self.pendingHeading = None
        self.pendingFit = None
        self.fitted = False
        self.fittedWidth = None
        self.autoFitToWindow = True
        self.categoryColumn = None
        self.categoryColors = {}
        TABLE_FILTERS.add(self)
        self.onChange = None
        self.selectedCells = set()
        self.parsedAmounts = {}
        self.selectionBorders = []
        self.selectionPending = None
        self.fixedSelectionTable = None
        self.dateColumn = lambda: None
        self.amountColumn = lambda: "amount"
        self.sumAllColumns = False
        self.copyColumns = None
        self.copyTitles = {}
        self.summary = tk.StringVar(value="Items: 0  |  Sum: 0,00 €")
        self.selectionSummary = tk.StringVar()
        self.selectedSummary = tk.StringVar()
        self.compactSummary = tk.StringVar()
        self.compactItemLabel = "Items"
        self.compactShowItems = True
        self.totalItemCount = None
        self.table.bind("<Button-1>", self.clickHeading, add="+")
        self.table.bind(
            "<Double-Button-1>", self.doubleClickHeading, add="+")
        self.table.bind("<Alt-Button-1>", self.selectAlt)
        self.table.bind("<<TreeviewSelect>>", self.updateSelectionSummary, add="+")
        self.table.bind("<<Copy>>", self.copyTable)
        for event in ("<ButtonRelease-1>", "<MouseWheel>"):
            self.table.bind(event, self.scheduleSelection, add="+")
        self.table.bind("<Configure>", self.scheduleSelection, add="+")
        self.table.bind("<Configure>", self.fitWhenMapped, add="+")
        self.table.bind("<Unmap>", self.hideCellSelection, add="+")
        self.table.bind("<Destroy>", self.destroy, add="+")
        self.table.bind("<Map>", self.fitWhenMapped)
        self.table.bind("<Map>", self.scheduleSelection, add="+")
        if responsiveControls:
            self.controls = createResponsiveToolbar(parent, pady=(0, 4))
        else:
            self.controls = ttk.Frame(parent)
            self.controls.pack(fill="x", pady=(0, 4))
        ttk.Label(self.controls, text="Filter:").pack(side="left")
        self.text = tk.StringVar()
        ttk.Entry(self.controls, textvariable=self.text).pack(side="left", fill="x", expand=True, padx=6)
        ttk.Button(self.controls, text="Clear", command=lambda: self.text.set("")).pack(side="left")
        ttk.Button(self.controls, text="Columns...", command=lambda: selectColumns(self)).pack(side="left", padx=(6, 0))
        self.text.trace_add("write", self.apply)
        self.updateSelectionSummary()

    def showSelectionSummary(self, parent=None):
        if parent is None:
            label = ttk.Label(self.controls, textvariable=self.selectionSummary)
            label.pack(side="left", padx=(12, 0))
        else:
            label = ttk.Label(parent, textvariable=self.selectionSummary)
            label.pack(fill="x", padx=(0, 6))
        return label

    def showCompactSummary(
            self, parent, itemLabel="Items", showItems=True, separator=False):
        self.compactItemLabel = itemLabel
        self.compactShowItems = showItems
        if separator: ttk.Label(parent, text="|").pack(side="left", padx=(8, 0))
        label = ttk.Label(parent, textvariable=self.compactSummary)
        label.pack(side="left", padx=(6, 0) if separator else (12, 0))
        self.updateSelectionSummary()
        return label

    def showTableCompactSummary(self, parent):
        self.totalItemCount = lambda: sum(
            item not in self.pinnedItems for item in self.items)
        return self.showCompactSummary(parent, separator=True)

    def copyTable(self, event=None):
        selected = self.table.selection()
        items = list(selected or self.table.get_children())
        displayed = self.copyColumns or self.table["displaycolumns"]
        if displayed == ("#all",): displayed = self.table["columns"]
        columns = [column for column in displayed if column in self.table["columns"]]
        titles = [
            self.copyTitles.get(
                column,
                self.table.heading(column, "text").replace(
                    " ▾", "").rstrip(" *"))
            for column in columns]
        rows = [[str(self.table.set(item, column)) for column in columns] for item in items]
        try:
            self.table.winfo_toplevel().clipboard_clear()
            self.table.winfo_toplevel().clipboard_append(
                "\n".join("\t".join(row) for row in [titles, *rows]))
        except tk.TclError:
            return "break"
        return "break"

    def selectCell(self, event, column=None):
        table = event.widget
        if table.identify_region(event.x, event.y) != "cell": return
        item = table.identify_row(event.y)
        if not item or item in self.pinnedItems: return "break"
        column = column or table.column(table.identify_column(event.x), "id")
        self.toggleCell(item, column)
        return "break"

    def selectAlt(self, event, column=None):
        if event.widget.identify_region(
                event.x, event.y) == "heading":
            return self.selectColumn(event, column)
        return self.selectCell(event, column)

    def toggleCell(self, item, column):
        selected = self.table.selection()
        if selected: self.table.selection_remove(*selected)
        cell = (item, column)
        if cell in self.selectedCells: self.selectedCells.remove(cell)
        else: self.selectedCells.add(cell)
        self.updateSelectionSummary()
        self.scheduleSelection()

    def selectColumn(self, event, column=None):
        table = event.widget
        if table.identify_region(event.x, event.y) != "heading": return
        column = column or table.column(table.identify_column(event.x), "id")
        self.toggleColumn(column)
        return "break"

    def toggleColumn(self, column):
        cells = {(item, column) for item in self.table.get_children() if item not in self.pinnedItems}
        selected = self.table.selection()
        if selected: self.table.selection_remove(*selected)
        if cells and cells <= self.selectedCells: self.selectedCells.difference_update(cells)
        else: self.selectedCells.update(cells)
        self.updateSelectionSummary()
        self.scheduleSelection()

    def scheduleSelection(self, event=None):
        if self.selectionPending is None: self.selectionPending = self.table.after_idle(self.drawSelection)
