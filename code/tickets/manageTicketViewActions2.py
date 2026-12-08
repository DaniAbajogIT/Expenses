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


class TicketsViewActions2Mixin:
    def refresh(self):
        if self.editor is not None: return
        selected = (
            self.currentTicket.identifier if self.currentTicket else None)
        self.tickets = {
            ticket.identifier: ticket
            for ticket in ticketRows(self.connection)}
        self.ticketLabels = {
            (f"{ticket.name} | No movement"
             if ticket.movementId is None
             else f"{ticket.movementDate} | {ticket.name} | "
                  f"{ticket.movementDescription} | "
                  f"{formatAmount(ticket.movementCents)}"):
            ticket.identifier
            for ticket in self.tickets.values()}
        self.ticketPicker.configure(
            values=(
                self.allMovementsLabel, self.newTicketLabel,
                self.chooseMovementTicketLabel, *self.ticketLabels))
        self.loadReferenceCaches()
        if self.pendingNewTicket:
            self.renderItems()
            return
        if self.ticketProjectId is not None:
            self.loadProjectTickets()
            return
        if self.ticketAllMovements:
            self.loadAllMovementTickets()
            return
        if self.ticketSupplierScope is not None:
            self.loadSupplierTickets()
            return
        if self.ticketChartScope is not None:
            self.loadChartItems()
            return
        identifier = (
            selected if selected in self.tickets
            else next(iter(self.tickets), None))
        if identifier is None:
            self.currentTicket = None
            self.ticketChoice.set("")
            self.scopeTicketIds = []
            self.items = []
            self.draftItem = self.newDraftItem()
            self.renderItems()
            return
        label = next(
            label for label, ticketId
            in self.ticketLabels.items()
            if ticketId == identifier)
        self.ticketChoice.set(label)
        self.selectTicket()

    def selectTicket(self, event=None):
        previousLabel = getattr(self, "activeTicketLabel", "")
        selectedLabel = self.ticketChoice.get()
        if self.editor is not None and not self.finishItemEdit():
            self.ticketChoice.set(previousLabel)
            return
        self.ticketChoice.set(selectedLabel)
        self.cancelItemEditSchedule()
        if self.ticketChoice.get() == self.newTicketLabel:
            self.ticketChoice.set("")
            self.openNewTicket()
            return
        if self.ticketChoice.get() == self.chooseMovementTicketLabel:
            self.ticketChoice.set("")
            self.openMovementTicketChooser()
            return
        if self.ticketChoice.get() == self.allMovementsLabel:
            self.showAllMovementTickets()
            return
        identifier = self.ticketLabels.get(
            self.ticketChoice.get())
        if identifier is None: return
        self.selectTicketRecord(identifier)

    def selectTicketRecord(self, identifier):
        self.pendingNewTicket = False
        self.ticketProjectId = None
        self.ticketMaterialId = None
        self.ticketSupplierScope = None
        self.ticketChartScope = None
        self.ticketAllMovements = False
        self.scopeTicketIds = [identifier]
        changedTicket = (
            self.currentTicket is None
            or self.currentTicket.identifier != identifier)
        self.currentTicket = self.tickets[identifier]
        self.items = loadTicketItems(
            self.connection, self.currentTicket.identifier)
        if changedTicket:
            self.defaultProjectId = None
        self.draftItem = self.newDraftItem()
        self.renderItems()

    def showProjectTickets(self, projectId, materialId=None):
        if not self.finishItemEdit(): return False
        self.pendingNewTicket = False
        self.cancelItemEditSchedule()
        self.ensureProjectTickets(projectId, materialId)
        self.ticketProjectId = projectId
        self.ticketMaterialId = materialId
        self.ticketSupplierScope = None
        self.ticketChartScope = None
        self.ticketAllMovements = False
        self.currentTicket = None
        self.defaultProjectId = projectId
        self.refresh()
        return True

    def ensureProjectTickets(self, projectId, materialId=None):
        if materialId is None:
            movements = self.connection.execute(
                "SELECT movementId FROM project_movements "
                "WHERE projectId = ? AND NOT EXISTS "
                "(SELECT 1 FROM movement_items mi "
                "JOIN tickets t ON t.id = mi.ticketId "
                "WHERE t.movementId = project_movements.movementId)",
                (projectId,))
        else:
            from projectTickets import projectMaterialScopeIds
            materialIds = projectMaterialScopeIds(
                self.connection, projectId, materialId)
            placeholders = ", ".join("?" for _ in materialIds)
            movements = self.connection.execute(
                "SELECT movementId FROM project_material_movements "
                f"WHERE materialId IN ({placeholders}) AND NOT EXISTS "
                "(SELECT 1 FROM movement_items mi "
                "JOIN tickets t ON t.id = mi.ticketId "
                "WHERE t.movementId = "
                "project_material_movements.movementId)",
                materialIds) if materialIds else ()
        for (movementId,) in movements:
            ensureTicket(self.connection, movementId)

    def loadProjectTickets(self):
        scope = loadProjectTicketScope(
            self.connection, self.tickets,
            self.ticketProjectId, self.ticketMaterialId)
        if scope is None:
            self.ticketProjectId = None
            self.refresh()
            return
        self.scopeTicketIds = scope.ticketIds
        self.currentTicket = (
            self.tickets[self.scopeTicketIds[0]]
            if self.scopeTicketIds else None)
        self.items = scope.items
        self.draftItem = self.newDraftItem()
        self.ticketChoice.set(scope.label)
        self.renderItems()
