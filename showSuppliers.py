import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk

from createChartControls import createTabToolbar
from filterTable import TableFilter
from filterCategoryPopup import finishPopupFocus
from formatAmount import formatAmount
from manageSuppliers import deleteSupplier, saveSupplier, supplierRows
from projectTickets.manageTableEditing import TableEditing, guardTableEdit
from projectTickets.navigateTableCells import (
    nextEditableCell, revealTableCell)

from editSupplierRows import SuppliersViewEditsupplierrows
from refreshSupplierRows import SuppliersViewRefreshsupplierrows

class SuppliersView(SuppliersViewEditsupplierrows, SuppliersViewRefreshsupplierrows, TableEditing, ttk.Frame):
    editableColumns = ("supplier",)
    draftEntryColumn = "supplier"
    def __init__(
            self, parent, connection, onChange, onTicketsOpen=None,
            deferRefresh=False):
        super().__init__(parent)
        self.connection = connection
        self.onChange = onChange
        self.onTicketsOpen = onTicketsOpen
        controls = createTabToolbar(self, pady=(0, 6))
        self.tabControls = controls
        ttk.Button(
            controls, text="Delete suppliers",
            command=self.deleteSelected).pack(side="left")
        self.summary = tk.StringVar()
        ttk.Label(
            controls, textvariable=self.summary).pack(
                side="left", padx=(12, 0))
        self.table = ttk.Treeview(
            self, columns=(
                "supplier", "products", "tickets", "items", "spent"),
            show="headings", selectmode="browse")
        for column, title, width in (
                ("supplier", "Supplier", 320),
                ("products", "Products", 90),
                ("tickets", "Tickets", 90),
                ("items", "Items", 90),
                ("spent", "Spent", 120)):
            self.table.heading(column, text=title)
            self.table.column(
                column, width=width,
                anchor="e" if column != "supplier" else "w")
        self.table.pack(fill="both", expand=True)
        self.tableFilter = TableFilter(self, self.table)
        self.tableFilter.controls.pack_forget()
        self.tableFilter.showTableCompactSummary(controls)
        self.table.bind("<Double-Button-1>", self.editCell)
        self.table.bind(
            "<Double-Button-1>", self.openSupplierTickets, add="+")
        self.table.bind("<Return>", self.editSelection)
        self.table.bind("<ButtonRelease-1>", self.editCell, add="+")
        self.table.bind("<Button-3>", self.openMenu)
        self.editor = None
        self.editorItem = None
        if not deferRefresh: self.refresh()

from bindClassMixins import bindClassMixins
bindClassMixins(SuppliersView, globals())
