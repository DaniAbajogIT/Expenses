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
from manageProducts import (
    productChoices, productMaterialUsageRows, productRows,
    productUsageRows)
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


class TicketsViewActions3Mixin:
    def showAllMovementTickets(self):
        if not self.finishItemEdit(): return
        self.pendingNewTicket = False
        self.cancelItemEditSchedule()
        self.ticketProjectId = None
        self.ticketMaterialId = None
        self.ticketSupplierScope = None
        self.ticketChartScope = None
        self.ticketAllMovements = True
        self.currentTicket = None
        self.defaultProjectId = None
        self.refresh()

    def loadAllMovementTickets(self):
        tickets = list(self.tickets.values())
        self.scopeTicketIds = [
            ticket.identifier for ticket in tickets]
        self.currentTicket = tickets[0] if tickets else None
        itemsByTicket = loadTicketItemsByIds(
            self.connection, [
                ticket.identifier for ticket in tickets])
        self.items = [
            item for ticket in tickets
            for item in itemsByTicket[ticket.identifier]]
        self.items.sort(key=lambda item: (
            item.projectId is not None or item.materialId is not None))
        self.draftItem = self.newDraftItem()
        self.ticketChoice.set(
            f"All tickets ({len(tickets)} tickets)")
        self.renderItems()

    def showSupplierTickets(self, supplier, kind):
        if not self.finishItemEdit(): return
        self.pendingNewTicket = False
        self.cancelItemEditSchedule()
        self.ticketProjectId = None
        self.ticketMaterialId = None
        self.ticketSupplierScope = (supplier, kind)
        self.ticketChartScope = None
        self.ticketAllMovements = False
        self.currentTicket = None
        self.defaultProjectId = None
        self.refresh()

    def showChartItems(self, label, itemIds):
        if not self.finishItemEdit(): return False
        self.pendingNewTicket = False
        self.cancelItemEditSchedule()
        self.ticketProjectId = self.ticketMaterialId = None
        self.ticketSupplierScope = None
        self.ticketAllMovements = False
        self.ticketChartScope = (label, frozenset(itemIds))
        self.currentTicket = None
        self.defaultProjectId = None
        self.refresh()
        return True

    def loadChartItems(self):
        label, itemIds = self.ticketChartScope
        itemsByTicket = loadTicketItemsByIds(self.connection, list(self.tickets))
        self.items = [item for ticketId in self.tickets
                      for item in itemsByTicket[ticketId] if item.identifier in itemIds]
        matching = {item.ticketId for item in self.items}
        self.scopeTicketIds = [ticketId for ticketId in self.tickets if ticketId in matching]
        self.currentTicket = self.tickets[self.scopeTicketIds[0]] if self.scopeTicketIds else None
        self.draftItem = self.newDraftItem()
        self.ticketChoice.set(f"{label} ({len(self.scopeTicketIds)} tickets)")
        self.renderItems()

    def loadSupplierTickets(self):
        supplier, kind = self.ticketSupplierScope
        condition = (
            "p.supplier = ? COLLATE NOCASE"
            if kind == "products"
            else "t.supplier = ? COLLATE NOCASE"
            if kind == "tickets"
            else "mi.supplier = ? COLLATE NOCASE")
        rows = self.connection.execute(
            "SELECT DISTINCT t.id, mi.id FROM tickets t "
            "JOIN movement_items mi ON mi.ticketId = t.id "
            "LEFT JOIN products p ON "
            "(p.id = mi.productId OR "
            "((mi.productId IS NULL OR mi.productId <= 0) "
            "AND p.concept = mi.concept COLLATE NOCASE "
            "AND p.magnitude = mi.magnitude COLLATE NOCASE)) "
            f"WHERE {condition}", (supplier,)).fetchall()
        ticketIds = {ticketId for ticketId, _ in rows}
        itemIds = {
            ticketId: {
                itemId for rowTicketId, itemId in rows
                if rowTicketId == ticketId}
            for ticketId in ticketIds}
        self.scopeTicketIds = [
            ticketId for ticketId in self.tickets
            if ticketId in ticketIds]
        self.currentTicket = (
            self.tickets[self.scopeTicketIds[0]]
            if self.scopeTicketIds else None)
        self.items = []
        itemsByTicket = loadTicketItemsByIds(
            self.connection, self.scopeTicketIds)
        for ticketId in self.scopeTicketIds:
            for item in itemsByTicket[ticketId]:
                if item.identifier in itemIds[ticketId]:
                    self.items.append(item)
        self.draftItem = self.newDraftItem()
        self.ticketChoice.set(
            f"Supplier: {supplier} "
            f"({len(self.scopeTicketIds)} tickets)")
        self.renderItems()

    def askProductChangeAction(self, product, item, usage):
        return showProductEditImpactDecision(
            self, product, {
                "concept": item.concept,
                "magnitude": item.magnitude,
                "unitPrice": formatAmount(item.unitPriceCents),
                "supplier": item.supplier,
            }, usage, productMaterialUsageRows(
                self.connection, product.identifier))

    def loadReferenceCaches(self):
        self.projects = assignmentOptions(self.connection)
        self.projectMaterials = {
            projectId: materialChoices(self.connection, projectId)
            for projectId in self.projects.values()}
        self.productCatalog = productRows(self.connection)
        self.ticketCreatedProductIds.intersection_update(
            product.identifier for product in self.productCatalog)
        self.products = productChoices(self.productCatalog)
        self.productsByName = {}
        for product in self.productCatalog:
            self.productsByName.setdefault(
                product.concept.casefold(), product)
        self.suppliers = supplierNames(self.connection)
        self.units = unitNames(self.connection)

    def openNewTicket(self):
        if not self.finishItemEdit(): return
        self.cancelItemEditSchedule()
        self.pendingNewTicket = True
        self.currentTicket = None
        self.ticketProjectId = self.ticketMaterialId = None
        self.ticketSupplierScope = None
        self.ticketChartScope = None
        self.ticketAllMovements = False
        self.scopeTicketIds = []
        self.items = []
        self.defaultProjectId = None
        self.draftItem = self.newDraftItem()
        self.ticketChoice.set(self.pendingTicketLabel)
        self.renderItems()
        self.itemEditSchedule = self.after_idle(self.startScheduledItemEdit)
