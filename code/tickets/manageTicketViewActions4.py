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


class TicketsViewActions4Mixin:
    def openMovementTicketChooser(self, assignTicketId=None):
        try:
            return showMovementTicketChooser(
                self, self.connection, assignTicketId,
                self.addSelectedMovementTicket)
        except (sqlite3.Error, ValueError) as error:
            messagebox.showerror("Choose movement failed", str(error), parent=self)
            return None

    def addSelectedMovementTicket(
            self, table, window, assignTicketId=None):
        selection = table.selection()
        if not selection:
            messagebox.showinfo(
                "Choose movement",
                "Select a movement first.",
                parent=window)
            return
        movementId = int(selection[0])
        if assignTicketId is not None:
            try:
                assignTicketMovement(
                    self.connection, assignTicketId, movementId)
                self.currentTicket = loadTicketById(
                    self.connection, assignTicketId)
            except (sqlite3.Error, ValueError) as error:
                messagebox.showerror(
                    "Assign movement failed", str(error),
                    parent=window)
                return None
            window.destroy()
            self.refresh()
            self.onChange()
            return assignTicketId
        window.destroy()
        return self.createTicket(movementId)

    def assignCurrentTicketMovement(self):
        ticket = self.selectedScopeTicket()
        if ticket is None:
            messagebox.showinfo(
                "Assign movement",
                "Select a ticket first.",
                parent=self)
            return
        if ticket.movementId is not None:
            messagebox.showinfo(
                "Assign movement",
                "This ticket already has a movement.",
                parent=self)
            return
        return self.openMovementTicketChooser(ticket.identifier)

    def unassignCurrentTicketMovement(self):
        ticket = self.selectedScopeTicket()
        if ticket is None:
            messagebox.showinfo("Unassign movement", "Select a ticket first.", parent=self)
            return
        if not self.finishItemEdit(): return
        try:
            unassignTicketMovement(self.connection, ticket.identifier)
        except (sqlite3.Error, ValueError) as error:
            messagebox.showerror("Unassign movement failed", str(error), parent=self)
            return
        self.refresh()
        self.onChange()

    def createTicket(self, movementId=None):
        if not self.finishItemEdit(): return None
        self.cancelItemEditSchedule()
        try:
            identifier = ensureTicket(
                self.connection, movementId)
            self.currentTicket = (
                loadTicket(self.connection, movementId)
                if movementId is not None
                else loadTicketById(self.connection, identifier))
            self.ticketProjectId = None
            self.ticketMaterialId = None
            self.ticketSupplierScope = None
            self.ticketChartScope = None
            self.ticketAllMovements = False
            self.pendingNewTicket = False
            self.scopeTicketIds = [identifier]
            self.defaultProjectId = None
        except (sqlite3.Error, ValueError) as error:
            messagebox.showerror(
                "New ticket failed", str(error), parent=self)
            return None
        self.refresh()
        self.onChange()
        self.cancelItemEditSchedule()
        self.itemEditSchedule = self.after_idle(
            self.startScheduledItemEdit)
        return identifier

    def startScheduledItemEdit(self):
        self.itemEditSchedule = None
        self.startItemEdit("__new", "product")

    def deleteSelected(self):
        ticket = self.selectedScopeTicket()
        if ticket is None:
            if self.ticketAllMovements or self.ticketChartScope is not None:
                messagebox.showinfo("Select ticket", "Select items from one ticket.", parent=self)
            return
        if not messagebox.askyesno(
                "Delete ticket",
                f'Delete ticket "{ticket.name}" and its items?',
                parent=self):
            return
        self.cancelItemEdit()
        try:
            deleteTicket(self.connection, ticket.identifier)
        except (sqlite3.Error, ValueError) as error:
            messagebox.showerror(
                "Delete ticket failed", str(error), parent=self)
            return
        self.currentTicket = None
        self.refresh()
        self.onChange()

    def selectedScopeTicket(self):
        if not self.ticketAllMovements and (
                self.ticketChartScope is None or len(self.scopeTicketIds) <= 1):
            return self.currentTicket
        identifiers = set()
        for row in self.table.selection():
            if row.startswith("ticket:"):
                identifiers.add(int(row.removeprefix("ticket:")))
            elif row != "__new" and self.isEditableItem(row):
                identifiers.add(self.editedItem(row).ticketId)
        identifiers.discard(None)
        if len(identifiers) != 1: return None
        return self.tickets.get(next(iter(identifiers)))

    def draftScope(self):
        return (
            self.pendingNewTicket, self.ticketProjectId, self.ticketMaterialId,
            self.ticketSupplierScope, self.ticketChartScope, self.ticketAllMovements, tuple(self.scopeTicketIds))

    def newDraftItem(self):
        self.draftMaterialExplicit = False
        if self.clearedDraftScope == self.draftScope(): return Item()
        self.clearedDraftScope = None
        if self.items: return Item()
        ticket = self.currentTicket
        item = Item(
            ticketId=(self.scopeTicketIds[0]
                      if len(self.scopeTicketIds) == 1 else None),
            projectId=self.defaultProjectId,
            supplier=ticket.supplier if ticket else "")
        self.applyDefaultAssignment(item)
        return item
