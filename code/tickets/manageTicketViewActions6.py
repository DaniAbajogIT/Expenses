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


class TicketsViewActions6Mixin:
    def editedItem(self, identifier):
        return (
            self.draftItem if identifier == "__new"
            else self.items[int(identifier)])

    def isEditableItem(self, identifier):
        if identifier == "__new": return True
        try: index = int(identifier)
        except (TypeError, ValueError): return False
        return 0 <= index < len(self.items)

    def ticketChoices(self):
        return {
            self.ticketDisplayName(ticketId): ticketId
            for ticketId in (
                self.scopeTicketIds
                if self.scopeTicketIds
                else ([self.currentTicket.identifier]
                      if self.currentTicket else list(self.tickets)))}

    def movementTicketChoices(self):
        choices = {self.newTicketChoiceLabel: ("new", None)}
        self.ticketSearchNames = {}
        def addName(name, choice):
            if name:
                self.ticketSearchNames.setdefault(categoryText(name), set()).add(choice)
        for ticket in self.tickets.values():
            if ticket.movementId is None:
                choice = ("ticket", ticket.identifier)
                choices[f"{ticket.name} | No movement | #{ticket.identifier}"] = choice
                addName(ticket.name, choice)
        for movementId, date, movementType, description, cents, account, ticketId in self.connection.execute(
                "SELECT m.id, m.date, m.type, m.description, m.cents, m.account, t.id "
                "FROM movements m LEFT JOIN tickets t ON t.movementId = m.id "
                "ORDER BY m.date DESC, m.id DESC"):
            ticketName = self.tickets[ticketId].name if ticketId in self.tickets else ""
            label = f"{date} | {description} | {formatAmount(cents)} | {account} | {movementType} | #{movementId}"
            if ticketName and ticketName != description:
                label += f" | {ticketName}"
            choice = ("ticket", ticketId) if ticketId else ("movement", movementId)
            choices[label] = choice
            addName(description, choice)
            addName(ticketName, choice)
        return choices

    def saveScopeItems(self, ticketIds, deletedItemIds=(), autoAssignMaterial=False, variousItem=None,
                       unassignTicketId=None, unassignMovementId=None):
        deletedItemIds = set(deletedItemIds)
        for ticketId in set(ticketIds):
            saveTicketItems(
                self.connection, ticketId,
                self.ticketItemsForSave(
                    ticketId, deletedItemIds), autoAssignMaterial, variousItem,
                unassignMovementId if ticketId == unassignTicketId else None)

    def ticketItemsForSave(self, ticketId, deletedItemIds=()):
        deletedItemIds = set(deletedItemIds)
        visible = [
            item for item in self.items
            if item.ticketId == ticketId]
        if (self.ticketProjectId is None
                and self.ticketSupplierScope is None
                and self.ticketChartScope is None
                and ticketId in self.scopeTicketIds):
            return visible
        visibleIds = {
            item.identifier for item in self.items
            if item.identifier is not None}
        return [
            item for item in loadTicketItems(
                self.connection, ticketId)
            if item.identifier not in visibleIds
            and item.identifier not in deletedItemIds] + visible

    def fitItemToTicket(self, item):
        ticket = self.tickets.get(item.ticketId)
        if ticket is None or ticket.movementId is None:
            return
        items = self.ticketItemsForSave(item.ticketId)
        if not any(candidate is item for candidate in items):
            items.append(item)
        requestedTotal = sum(candidate.totalCents()
                            for candidate in items)
        movementTotal = abs(ticket.movementCents)
        if requestedTotal <= movementTotal: return
        price = abs(item.unitPriceCents)
        otherTotal = sum(
            candidate.totalCents()
            for candidate in items
            if candidate is not item)
        remaining = max(0, movementTotal - otherTotal)
        units = Decimal(remaining) / Decimal(price) if price else Decimal(0)
        adjusted = format(units.normalize(), "f")
        choice = showTicketAmountDecision(
            self, item.concept, requestedTotal, movementTotal, adjusted)
        if choice == "adjust": item.units = adjusted
        return choice
