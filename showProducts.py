import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk

from createChartControls import createTabToolbar
from filterTable import TableFilter
from filterCategoryPopup import bindCategoryPopup, finishPopupFocus
from formatAmount import formatAmount
from manageProducts import (
    deleteProducts, productMaterialUsageRows, productRows,
    productUsageRows, saveProduct)
from configureToolWindow import configureToolWindow
from manageSuppliers import saveSupplier, supplierNames
from manageUnits import saveUnit, unitNames
from parseBankAmount import parseBankAmount
from projectTickets.showTicketDialogs import (
    showProductEditImpactDecision)
from bindClassMixins import bindClassMixins
from editProductRows import EditProductRowsMixin
from deleteProductRows import DeleteProductRowsMixin
from manageProductChanges import ManageProductChangesMixin
from projectTickets.manageTableEditing import TableEditing, guardTableEdit
from projectTickets.navigateTableCells import (
    nextEditableCell, revealTableCell)


class ProductsView(EditProductRowsMixin, DeleteProductRowsMixin, ManageProductChangesMixin, TableEditing, ttk.Frame):
    editableColumns = ("concept", "magnitude", "unitPrice", "supplier")
    draftEntryColumn = "concept"
    def __init__(
            self, parent, connection, onChange,
            onReferenceOpen=None, deferRefresh=False):
        super().__init__(parent)
        self.connection = connection
        self.onChange = onChange
        self.onReferenceOpen = onReferenceOpen
        controls = createTabToolbar(self, pady=(0, 6))
        self.tabControls = controls
        ttk.Button(
            controls, text="Delete products",
            command=self.deleteSelected).pack(side="left")
        self.summary = tk.StringVar()
        ttk.Label(
            controls, textvariable=self.summary).pack(
                side="left", padx=(12, 0))
        self.table = ttk.Treeview(
            self, columns=(
                "concept", "magnitude", "unitPrice", "supplier"),
            show="headings", selectmode="extended")
        for column, title, width in (
                ("concept", "Product", 330),
                ("magnitude", "Unit", 130),
                ("unitPrice", "Price / unit", 120),
                ("supplier", "Supplier", 250)):
            self.table.heading(column, text=title)
            self.table.column(
                column, width=width,
                anchor="e" if column == "unitPrice" else "w")
        self.table.pack(fill="both", expand=True)
        self.table.bind("<Double-Button-1>", self.editCell)
        self.table.bind("<ButtonRelease-1>", self.editCell, add="+")
        self.table.bind("<Button-3>", self.openMenu)
        self.table.bind("<Return>", self.editSelection)
        self.tableFilter = TableFilter(self, self.table)
        self.tableFilter.controls.pack_forget()
        self.tableFilter.showTableCompactSummary(controls)
        self.bind(
            "<Destroy>", self.cancelPopupSchedule, add="+")
        self.editor = None
        self.editorItem = self.editorColumn = None
        self.popupSchedule = None
        self.finishingEdit = False
        self.suppliers = []
        self.units = []
        self.productsById = {}
        if not deferRefresh: self.refresh()
















    def refresh(self, preserveOrder=False):
        if self.editor is not None: return
        currentOrder = [
            int(item) for item in self.table.get_children()
            if item != "__new"]
        self.tableFilter.clear(notify=False)
        products = productRows(self.connection)
        if preserveOrder:
            byId = {
                product.identifier: product for product in products}
            products = [
                byId[identifier] for identifier in currentOrder
                if identifier in byId] + [
                    product for product in products
                    if product.identifier not in currentOrder]
        self.productsById = {
            product.identifier: product for product in products}
        self.suppliers = supplierNames(self.connection)
        self.units = unitNames(self.connection)
        for product in products:
            self.table.insert(
                "", "end", iid=str(product.identifier),
                values=(
                    product.concept, product.magnitude,
                    formatAmount(product.unitPriceCents),
                    product.supplier),
                tags=("productRow",))
        self.table.tag_configure(
            "productRow", background="#f7f0fa")
        self.ensureDraftRow()
        self.loadEditedRows()
        self.summary.set(f" | Products: {len(products)}  | New row")

bindClassMixins(ProductsView, globals())
