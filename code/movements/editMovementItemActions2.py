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


class MovementItemsViewActions2Mixin:
    def updateSummary(self):
        itemTotal = sum(item.totalCents() for item in self.items)
        self.movementSummary.set(
            f" | Movement: {formatAmount(self.movementCents)}"
            f" | Items: {formatAmount(itemTotal)}"
            f" | Difference: "
            f"{formatAmount(self.movementCents - itemTotal)}")

    def addItem(self):
        self.items.append(Item())
        self.render()
        item = str(len(self.items) - 1)
        self.table.selection_set(item)
        self.table.see(item)

    def editedItem(self, identifier):
        return (
            self.draftItem if identifier == "__new"
            else self.items[int(identifier)])

    def deleteItems(self):
        selected = sorted(
            (int(item) for item in self.table.selection()
             if item != "__new"), reverse=True)
        if not selected: return
        if not messagebox.askyesno(
                "Delete items",
                f"Delete {len(selected)} selected item(s)?",
                parent=self.window):
            return
        for index in selected: self.items.pop(index)
        self.render()

    def openItemMenu(self, event):
        item = self.table.identify_row(event.y)
        if not item: return
        if item not in self.table.selection():
            self.table.selection_set(item)
        menu = tk.Menu(self.table, tearoff=False)
        menu.add_command(
            label="Delete selected items...",
            command=self.deleteItems)
        menu.bind("<Unmap>", lambda event: menu.destroy(), add="+")
        menu.post(event.x_root, event.y_root)
        return "break"

    def editCell(self, event):
        if self.table.identify_region(event.x, event.y) != "cell":
            return
        item = self.table.identify_row(event.y)
        column = self.table.column(
            self.table.identify_column(event.x), "id")
        if not item or column == "total": return
        self.startTableEdit(item, column)
        return "break"

    def startTableEdit(self, item, column):
        if not self.finishEdit() or not self.table.exists(item): return
        bounds = self.table.bbox(item, column)
        if not bounds: return
        if column == "project":
            self.editor = ttk.Combobox(
                self.table, values=tuple(self.projects))
            self.editor.set(
                self.table.set(item, column))
        elif column == "magnitude":
            self.editor = ttk.Combobox(
                self.table, values=self.units)
            self.editor.set(self.table.set(item, column))
        elif column == "concept":
            self.editor = ttk.Combobox(
                self.table, values=tuple(self.products))
            self.editor.set(self.table.set(item, column))
            self.editor.bind(
                "<<ComboboxSelected>>", self.applyProduct)
        elif column == "supplier":
            self.editor = ttk.Combobox(
                self.table, values=self.suppliers)
            self.editor.set(self.table.set(item, column))
        else:
            self.editor = ttk.Entry(self.table)
            self.editor.insert(0, self.table.set(item, column))
        self.editorItem = item
        self.editorColumn = column
        x, y, width, height = bounds
        self.editor.place(x=x, y=y, width=width, height=height)
        self.editor.bind("<Return>", self.finishEditReturn)
        self.editor.bind("<KP_Enter>", self.finishEditReturn)
        self.editor.bind("<Tab>", self.finishEditReturn)
        self.editor.bind("<Escape>", self.cancelEdit)
        if isinstance(self.editor, ttk.Combobox):
            self.bindTablePopupReturn(self.editor, self.finishEdit)
            if column in ("concept", "supplier", "magnitude"):
                bindCategoryPopup(
                    self.editor,
                    lambda: tuple(
                        self.products if column == "concept"
                        else self.suppliers
                        if column == "supplier"
                        else self.units))
            if column != "concept":
                self.editor.bind(
                    "<<ComboboxSelected>>", self.finishEdit)
            bindComboboxFocusOut(self.editor, self.finishEdit)
        else:
            self.editor.bind("<FocusOut>", self.finishEdit)
        self.editor.focus_set()
        if hasattr(self.editor, "selection_range"):
            self.editor.selection_range(0, "end")
        if isinstance(self.editor, ttk.Combobox):
            openComboboxPopup(self.editor)
        return "break"

    def finishEditReturn(self, event=None):
        self.moveTableEdit(self.finishEdit)
        return "break"
