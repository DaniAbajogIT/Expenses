import sqlite3
import tkinter as tk
from dataclasses import replace
from decimal import Decimal
from tkinter import messagebox, ttk
from configureToolWindow import configureToolWindow
from createResponsiveToolbar import createResponsiveToolbar
from filterCategoryPopup import (
    bindCategoryPopup, bindComboboxFocusOut, openComboboxPopup)
from filterTable import TableFilter
from formatAmount import formatAmount
from movementItems import (
    Item, loadMovementItems, saveMovementItems, updateItemValue)
from manageProjects import (
    assignmentOptions, saveMovementProject, saveProject)
from manageProducts import (
    productChoices, productRows, saveProduct)
from manageTickets import ensureTicket, loadTicket, saveTicket
from manageSuppliers import supplierNames
from manageUnits import saveUnit, unitNames
from projectTickets.editTicketItems import (
    applyProduct, findLatestProjectItem, resolveProduct)
from projectTickets.ensureTicketCatalog import ensureSupplier
from projectTickets.manageTableEditing import TableEditing
from projectTickets.checkTicketBudget import confirmTicketBudget


class MovementItemsViewActions3Mixin:
    def finishEdit(self, event=None):
        if self.editor is None: return True
        editor, index, column = (
            self.editor, self.editorItem, self.editorColumn)
        item = self.editedItem(index)
        value = editor.get().strip()
        try:
            if column == "project":
                assignment = self.projects.get(value)
                if assignment is None and value:
                    if not messagebox.askyesno(
                            "Create project",
                            f'Create project "{value}" and assign this item?',
                            parent=self.window):
                        return False
                    assignment = saveProject(self.connection, value)
                    self.projects[value] = assignment
                item.projectId = assignment
                item.materialId = None
            else:
                if (column == "supplier" and value
                        and value.casefold() not in {
                            name.casefold() for name in self.suppliers}
                        and not messagebox.askyesno(
                            "Create supplier",
                            f'Create supplier "{value}"?',
                            parent=self.window)):
                    editor.focus_set()
                    return False
                if column == "supplier" and value:
                    ensureSupplier(
                        self.connection, value, self.suppliers)
                if column == "magnitude":
                    saveUnit(self.connection, value)
                    if value.casefold() not in {
                            unit.casefold() for unit in self.units}:
                        self.units.append(value)
                        self.units.sort(key=str.casefold)
                product = (
                    self.productForValue(value)
                    if column == "concept" else None)
                if product is not None:
                    applyProduct(item, product)
                else:
                    updateItemValue(item, column, value)
                if column == "concept" and value and item.projectId not in self.projects.values():
                    previous = findLatestProjectItem(item, self.items, set(self.projects.values()))
                    item.projectId = (
                        previous.projectId if previous is not None
                        else next(iter(self.projects.values()), None))
                if (column == "concept" and product is None and value
                        and not any(
                            product.concept.casefold() == value.casefold()
                            for product in self.products.values())
                        and messagebox.askyesno(
                            "Create product",
                            f'Add "{value}" to Products?',
                            parent=self.window)):
                    supplier = item.supplier
                    productId = saveProduct(
                        self.connection, value,
                        item.magnitude,
                        formatAmount(
                            item.unitPriceCents),
                        supplier)
                    product = next(
                        candidate for candidate in productRows(
                            self.connection)
                        if candidate.identifier == productId)
                    item.concept = product.concept
                    item.supplier = product.supplier
                    self.products = productChoices(
                        productRows(self.connection))
        except ValueError as error:
            messagebox.showerror(
                "Invalid item", str(error), parent=self.window)
            editor.focus_set()
            return False
        if index == "__new" and item.concept:
            self.items.append(item)
            self.draftItem = Item(supplier=self.ticketSupplier.get())
        self.editor = self.editorItem = self.editorColumn = None
        editor.destroy()
        self.render()
        self.lastTableEditItem = next(
            (str(position) for position, candidate in enumerate(self.items) if candidate is item),
            "__new" if index == "__new" else str(index))
        return True

    def applyProduct(self, event=None):
        if self.editorItem is None: return
        product = self.productForValue(self.editor.get())
        if product is None: return
        item = self.editedItem(self.editorItem)
        applyProduct(item, product)
        self.editor.set(product.concept)
        return self.finishEdit()

    def productForValue(self, value):
        return resolveProduct(
            tuple(self.products.values()), self.products, None, value)

    def cancelEdit(self, event=None):
        editor = self.editor
        self.editor = self.editorItem = self.editorColumn = None
        if editor is not None: editor.destroy()
        return "break"

    def save(self):
        if not self.finishEdit(): return
        try:
            supplier = self.ticketSupplier.get().strip()
            if (supplier and supplier.casefold() not in {
                    name.casefold() for name in self.suppliers}
                    and not messagebox.askyesno(
                        "Create supplier",
                        f'Create supplier "{supplier}"?',
                        parent=self.window)):
                self.ticketSupplierField.focus_set()
                return
            if not confirmTicketBudget(
                    self.connection, self.window, [self.ticket.identifier],
                    [replace(item, ticketId=self.ticket.identifier) for item in self.items],
                    autoAssignMaterial=True):
                return
            saveTicket(
                self.connection, self.ticket.identifier,
                self.ticketName.get(), supplier,
                self.ticketNotes.get("1.0", "end"))
            saveMovementItems(
                self.connection, self.movementId, self.items)
        except (sqlite3.Error, ValueError) as error:
            messagebox.showerror(
                "Save items failed", str(error), parent=self.window)
            return
        self.window.destroy()
        self.onSave()
