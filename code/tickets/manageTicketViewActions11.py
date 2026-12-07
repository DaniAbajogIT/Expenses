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


class TicketsViewActions11Mixin:
    def applyDefaultAssignment(self, item, selectFirst=False):
        projectIds = set(self.projects.values())
        candidates = self.ticketItemsForSave(item.ticketId) if item.ticketId is not None else self.items
        previous = findLatestProjectItem(item, candidates, projectIds)
        projectId = (
            previous.projectId if previous is not None
            else self.defaultProjectId)
        if projectId not in projectIds:
            projectId = (
                next(reversed(self.projects.values()), None)
                if selectFirst or len(self.projects) == 1
                else None)
        if item.projectId not in projectIds:
            item.projectId = projectId
        if not (item is self.draftItem and self.draftMaterialExplicit):
            if item.materialId is None or item is self.draftItem:
                item.materialId = self.defaultMaterialId(item, previous)

    def applyDefaultTicket(self, item):
        if item.ticketId is not None: return
        if self.items:
            item.ticketId = self.items[-1].ticketId
        elif len(self.scopeTicketIds) == 1:
            item.ticketId = self.scopeTicketIds[0]

    def cancelItemEdit(self, event=None):
        self.cancelPopupSchedule()
        self.closeTableEditor(restore=True)
        self.renderItems()
        return "break"

    def deleteItems(self):
        clearDraft = "__new" in self.table.selection()
        selected = sorted(
            int(item) for item in self.table.selection()
            if item != "__new" and self.isEditableItem(item))
        if not selected and not clearDraft: return
        if not selected:
            self.cancelPopupSchedule()
            self.cancelItemEditSchedule()
            self.closeTableEditor()
            self.clearedDraftScope = self.draftScope()
            self.draftItem = Item()
            self.draftMaterialExplicit = False
            self.renderItems()
            return
        if not messagebox.askyesno(
                "Delete items",
                f"Delete {len(selected)} selected item(s)?",
                parent=self):
            return
        self.cancelPopupSchedule()
        self.cancelItemEditSchedule()
        self.closeTableEditor()
        previousItems = list(self.items)
        ticketIds = {
            self.items[index].ticketId for index in selected}
        deletedItemIds = {
            self.items[index].identifier for index in selected
            if self.items[index].identifier is not None}
        for index in reversed(selected):
            self.items.pop(index)
        try:
            self.saveScopeItems(ticketIds, deletedItemIds)
        except (sqlite3.Error, ValueError) as error:
            self.items = previousItems
            self.renderItems()
            messagebox.showerror(
                "Delete item failed", str(error), parent=self)
            return
        if not self.items or clearDraft:
            self.clearedDraftScope = self.draftScope()
        self.draftItem = self.newDraftItem()
        self.renderItems()
        self.scheduleTableChange()

    def openMenu(self, event):
        item = self.table.identify_row(event.y)
        if item and item not in self.table.selection():
            self.table.selection_set(item)
        menu = tk.Menu(self.table, tearoff=False)
        if self.table.selection():
            menu.add_command(
                label="Delete selected items...",
                command=self.deleteItems)
        menu.bind("<Unmap>", lambda event: menu.destroy(), add="+")
        menu.post(event.x_root, event.y_root)
        return "break"
