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


class TicketsViewActions5Mixin:
    def projectName(self, identifier):
        if identifier is None: return ""
        return next((
            name for name, projectId in self.projects.items()
            if projectId == identifier), "Unknown")

    def movementName(self):
        ticket = self.currentTicket
        if ticket and ticket.movementId is None:
            return "No movement"
        return (
            f"{ticket.movementDate} | "
            f"{ticket.movementDescription} | "
            f"{formatAmount(ticket.movementCents)}"
            if ticket else "")

    def renderItems(self):
        self.activeTicketLabel = self.ticketChoice.get()
        self.tableFilter.clear(notify=False)
        for index, item in enumerate(self.items):
            self.table.insert(
                "", "end", iid=str(index),
                values=buildTicketItemRow(
                    item, self.ticketDisplayName(item.ticketId),
                    self.projectName(item.projectId),
                    self.materialName(item.materialId, item.projectId)),
                tags=("ticketRow",))
        self.table.tag_configure(
            "ticketRow", background="#edf4fa")
        if self.ticketAllMovements:
            populated = {item.ticketId for item in self.items}
            for ticketId in self.scopeTicketIds:
                ticket = self.tickets[ticketId]
                if ticket.movementId is None and ticketId not in populated:
                    self.table.insert(
                        "", "end", iid=f"ticket:{ticketId}",
                        values=(self.ticketDisplayName(ticketId), "", "", ticket.supplier))
        self.ensureDraftRow(
            (
                self.pendingTicketLabel if (self.pendingNewTicket and self.draftItem.ticketId is None
                                           and self.clearedDraftScope != self.draftScope())
                else self.ticketDisplayName(self.draftItem.ticketId),
                self.draftItem.concept,
                self.draftItem.units if self.draftItem.units != "1" else "",
                self.draftItem.supplier,
                self.draftItem.magnitude if self.draftItem.magnitude != "units" else "",
                formatAmount(self.draftItem.unitPriceCents)
                if self.draftItem.unitPriceCents else "", "",
                self.projectName(self.draftItem.projectId),
                self.materialName(self.draftItem.materialId, self.draftItem.projectId)
                if self.draftItem.materialId is not None else ""))
        self.loadEditedRows()
        self.updateItemSummary()

    def updateItemSummary(self):
        amount = sum(item.totalCents() for item in self.items)
        ticketIds = {
            item.ticketId for item in self.items
            if item.ticketId is not None}
        if self.currentTicket is not None:
            ticketIds.add(self.currentTicket.identifier)
        movementTicketIds = {
            ticketId for ticketId in ticketIds
            if ticketId in self.tickets
            and self.tickets[ticketId].movementId is not None}
        movementAmount = sum(
            abs(self.tickets[ticketId].movementCents)
            for ticketId in movementTicketIds)
        movementItemAmount = sum(
            item.totalCents() for item in self.items
            if item.ticketId in movementTicketIds)
        remaining = (
            "N/A" if not movementTicketIds
            else formatAmount(movementAmount - movementItemAmount))
        self.itemSummary.set(
            f" | Items: {len(self.items)}"
            f" | Amount: {formatAmount(amount)}"
            f" | Remaining: {remaining}"
            "  | New row")
        self.notifyTicketItemsChanged()

    def notifyTicketItemsChanged(self, event=None):
        self.event_generate("<<TicketItemsChanged>>")

    def getDisplayedItemIds(self):
        visible = self.table.get_children()
        selected = set(self.table.selection()).intersection(visible)
        return [
            self.items[int(row)].identifier for row in visible
            if (not selected or row in selected)
            and row != "__new" and self.isEditableItem(row)
            and self.items[int(row)].identifier is not None]

    def ticketDisplayName(self, ticketId):
        ticket = self.tickets.get(ticketId)
        if ticket is None: return ""
        return (
            f"{ticket.name} | No movement"
            if ticket.movementId is None
            else f"{ticket.movementDate} | {ticket.name}")

    def materialOptions(self, projectId):
        materials = list(self.projectMaterials.get(projectId, {}))
        if not materials or materials == ["Varios"]: return ["Varios"]
        return ["Split"] + materials

    def materialName(self, materialId, projectId):
        if not materialId or materialId <= 0:
            if projectId is not None and self.materialOptions(projectId) == ["Varios"]:
                return "Varios"
            return "Split"
        materials = self.projectMaterials.get(projectId, {})
        for name, material in materials.items():
            if material.identifier == materialId:
                return name
        return ""

    def selectItemColumn(self, event):
        if self.table.identify_region(
                event.x, event.y) != "cell":
            return
        self.itemColumn = self.table.column(
            self.table.identify_column(event.x), "id")

    def editNewItem(self, event):
        self.editItemAt(event)

    def editItemSelection(self, event=None):
        selection = self.table.selection()
        identifier = selection[0] if selection else "__new"
        if identifier.startswith("ticket:"):
            self.openEmptyTicket(identifier)
            return "break"
        column = (
            self.itemColumn if self.itemColumn != "total"
            else "product")
        self.startItemEdit(identifier, column)
        return "break"

    def editItemAt(self, event):
        if self.table.identify_region(event.x, event.y) != "cell":
            return
        identifier = self.table.identify_row(event.y)
        column = self.table.column(
            self.table.identify_column(event.x), "id")
        if identifier.startswith("ticket:"):
            self.openEmptyTicket(identifier)
            return "break"
        if not identifier or column == "total":
            return
        self.startItemEdit(identifier, column)
        return "break"

    def openEmptyTicket(self, item):
        if not self.finishItemEdit(): return
        identifier = int(item.removeprefix("ticket:"))
        ticket = self.tickets[identifier]
        self.ticketChoice.set(f"{ticket.name} | No movement")
        self.selectTicketRecord(identifier)
