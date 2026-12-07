import sqlite3
import tkinter as tk
from copy import deepcopy
from decimal import Decimal
from tkinter import messagebox, ttk
from createChartControls import createTabToolbar
from filterCategoryPopup import (
    bindCategoryPopup, categoryText, openComboboxPopup)
from filterTable import TableFilter
from formatAmount import formatAmount
from manageProducts import productChoices, productRows, productUsageRows
from manageTickets import (
    assignTicketMovement, deleteTicket, ensureTicket, loadTicket,
    loadTicketById, saveTicket, ticketRows, unassignTicketMovement)
from movementItems import (
    Item, loadTicketItems, loadTicketItemsByIds, saveTicketItems)
from manageSuppliers import normalizeSupplier, supplierNames
from manageUnits import saveUnit, unitNames
from projectTickets import (
    buildTicketItemRow, loadProjectTicketScope)
from projectTickets.loadProjectData import assignmentOptions, materialChoices
from projectTickets.editTicketItems import (
    applyProduct, assignProject, assignMaterial, findLatestProjectItem, resolveProduct,
    updateTicketItemValue)
from projectTickets.ensureTicketCatalog import (
    ensureSupplier, findMatchingProduct, saveItemProduct)
from projectTickets.showTicketDialogs import (
    showMovementTicketChooser, showNewProductDecision,
    showProductEditImpactDecision, showTicketAmountDecision)
from projectTickets.manageTableEditing import (
    TableEditing, guardTableEdit, nextEditableCell, revealTableCell)
from projectTickets.bindSearchPopup import bindSearchPopup
from projectTickets.checkTicketBudget import confirmTicketBudget


class TicketsViewActions7Mixin:
    def startItemEdit(self, identifier, column):
        self.cancelItemEditSchedule()
        if not identifier or column == "total": return
        bounds = self.prepareTableEdit(identifier, column, self.finishItemEdit)
        if not bounds: return
        if not self.isEditableItem(identifier):
            self.renderItems()
            return
        item = self.editedItem(identifier)
        if column == "ticket":
            self.editorTicketChoices = self.movementTicketChoices()
            ticketId = item.ticketId
            if identifier == "__new" and ticketId is None:
                ticketId = next((
                    self.editedItem(row).ticketId
                    for row in reversed(self.table.get_children())
                    if row != "__new" and self.isEditableItem(row)), None)
            editor = ttk.Combobox(
                self.table, values=tuple(self.editorTicketChoices))
            editor.set(next((
                label for label, choice in self.editorTicketChoices.items()
                if choice == ("ticket", ticketId)),
                self.table.set(identifier, column)))
        elif column == "project":
            editor = ttk.Combobox(
                self.table, values=tuple(self.projects),
                state="readonly")
            editor.set(self.table.set(identifier, column))
        elif column == "material":
            projectId = item.projectId
            if projectId and projectId in self.projectMaterials:
                materialChoices = self.materialOptions(projectId)
                editor = ttk.Combobox(
                    self.table, values=materialChoices,
                    state="readonly")
                currentValue = self.materialName(item.materialId, projectId)
                editor.set(currentValue if currentValue in materialChoices else materialChoices[0])
            else:
                editor = ttk.Entry(self.table)
                editor.insert(0, self.table.set(identifier, column))
        elif column == "magnitude":
            editor = ttk.Combobox(
                self.table, values=self.units)
            editor.set(self.table.set(identifier, column))
        elif column == "product":
            editor = ttk.Combobox(
                self.table, values=tuple(self.products))
            editor.set(self.table.set(identifier, column))
            editor.bind(
                "<<ComboboxSelected>>", self.applyProduct)
        elif column == "supplier":
            editor = ttk.Combobox(
                self.table, values=self.suppliers)
            editor.set(self.table.set(identifier, column))
        else:
            editor = ttk.Entry(self.table)
            editor.insert(0, self.table.set(identifier, column))
        self.editor = editor
        self.editorItem = identifier
        self.editorColumn = column
        self.bindTableEditor(
            editor, bounds, self.finishItemEdit, self.cancelItemEdit)
        if column == "ticket":
            def finishTicketReturn(event):
                self.moveTableEdit(
                    lambda: self.finishItemEdit(event),
                    "row" if event.keysym in (
                        "Return", "KP_Enter") else "column")
                return "break"
            editor.bind("<Return>", finishTicketReturn)
            editor.bind("<KP_Enter>", finishTicketReturn)
        if isinstance(editor, ttk.Combobox):
            if column in ("product", "ticket", "supplier"):
                bindSearchPopup(editor, lambda: (
                    tuple(self.products) if column == "product"
                    else tuple(self.suppliers) if column == "supplier"
                    else tuple(self.editorTicketChoices)),
                    preserveOrder=column == "ticket", matchWords=column == "ticket")
            elif column in ("magnitude", "material"):
                values = (
                    lambda: tuple(self.units)
                    if column == "magnitude"
                    else self.materialOptions(item.projectId)
                    if column == "material" else ())
                bindCategoryPopup(editor, values)
            if column == "ticket":
                editor.bind(
                    "<<ComboboxSelected>>",
                    lambda event: self.moveTableEdit(lambda: self.finishItemEdit(event)))
            elif column != "product":
                editor.bind(
                    "<<ComboboxSelected>>", self.finishItemEdit)
        if isinstance(editor, ttk.Combobox):
            openComboboxPopup(editor)
        if hasattr(editor, "selection_range"):
            editor.selection_range(0, "end")
        return "break"

    def startTableEdit(self, item, column):
        self.startItemEdit(item, column)

    def moveSavedTableEdit(
            self, item, column, previousRows, direction="column"):
        target = nextEditableCell(
            self.table, self.lastTableEditItem, column,
            self.editableColumns, previousRows, item, direction)
        if target and direction == "row":
            rows = self.table.get_children()
            rowPosition = rows.index(target[0])
            target = next((
                (row, column) for row in rows[rowPosition:]
                if column in self.editableColumns
                and self.isEditableItem(row)), None)
        if target and not self.isEditableItem(target[0]):
            rows = self.table.get_children()
            nextRow = next((row for row in rows[rows.index(target[0]) + 1:]
                            if self.isEditableItem(row)), None)
            target = (nextRow, target[1]) if nextRow else None
        if (target and target[0] == "__new" and item != "__new"
                and self.isEditableItem(self.lastTableEditItem)):
            savedItem = self.editedItem(self.lastTableEditItem)
            if self.draftItem.ticketId is None and savedItem.ticketId in self.tickets:
                self.draftItem.ticketId = savedItem.ticketId
                self.table.set("__new", "ticket", self.ticketDisplayName(savedItem.ticketId))
            display = self.table["displaycolumns"]
            count = len(self.table["columns"]) if display == ("#all",) else len(display)
            displayed = [self.table.column(f"#{index}", "id") for index in range(1, count + 1)]
            if (target[1] == "ticket" and self.draftItem.ticketId is not None
                    and "product" in displayed):
                target = ("__new", "product")
        if target and revealTableCell(self.table, *target): self.startTableEdit(*target)

    def finishItemEdit(self, event=None):
        if self.editor is None: return True
        if self.finishingItemEdit: return True
        if not self.isEditableItem(self.editorItem):
            self.closeTableEditor()
            return True
        if self.editorColumn in ("units", "magnitude", "unitPrice") and self.closeUnchangedTableEdit():
            return True
        self.finishingItemEdit = True
        snapshot = deepcopy((self.items, self.draftItem, self.defaultProjectId, self.draftMaterialExplicit))
        try:
            saved = self.finishItemEditAction(event)
            if not saved:
                self.items, self.draftItem, self.defaultProjectId, self.draftMaterialExplicit = snapshot
            return saved
        finally:
            self.finishingItemEdit = False
