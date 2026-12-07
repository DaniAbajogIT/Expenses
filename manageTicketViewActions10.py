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


class TicketsViewActions10Mixin:
    def setEditorValue(self, editor, value):
        if hasattr(editor, "set"):
            editor.set(value)
            return
        editor.delete(0, "end")
        editor.insert(0, value)

    def confirmNewSupplier(self, value):
        if (not value or value.casefold() in {
                name.casefold() for name in self.suppliers}):
            return True
        return messagebox.askyesno(
            "Create supplier", f'Supplier "{value}" does not exist. Create it?',
            parent=self, icon="warning", default="yes")

    def offerItemProductCreation(self, item, value):
        exists = any(
            product.concept.casefold() == value.casefold()
            for product in self.products.values())
        if not value or exists or not showNewProductDecision(self, value):
            return
        applyProduct(item, saveItemProduct(self.connection, item))
        self.ticketCreatedProductIds.add(item.productId)
        self.loadReferenceCaches()
        self.event_generate("<<TicketCatalogChanged>>")

    def syncLinkedProduct(
            self, editor, item, column, linkedProduct, previousSupplier):
        if column in (
                "magnitude", "unitPrice", "supplier"
        ) and not (item.productId and item.productId > 0):
            linkedProduct = findMatchingProduct(
                self.productCatalog, item.concept,
                item.magnitude, previousSupplier)
            if linkedProduct is not None:
                item.productId = linkedProduct.identifier
        if (linkedProduct is None
                or column not in (
                    "magnitude", "unitPrice", "supplier")
                or (item.magnitude == linkedProduct.magnitude
                    and item.unitPriceCents
                    == linkedProduct.unitPriceCents
                    and item.supplier == linkedProduct.supplier)):
            return True
        usage = [
            row for row in productUsageRows(
                self.connection, linkedProduct.identifier)
            if row[0] != item.identifier]
        action = (
            "edit"
            if (linkedProduct.identifier
                in self.ticketCreatedProductIds and not usage)
            else self.askProductChangeAction(
                linkedProduct, item, usage))
        if action == "cancel":
            applyProduct(item, linkedProduct)
            editor.focus_set()
            return False
        updateItems = action == "update"
        product = saveItemProduct(
            self.connection, item,
            linkedProduct.identifier
            if action in ("edit", "update") else None,
            updateItems)
        applyProduct(item, product)
        if updateItems:
            for linkedItem in self.items:
                if linkedItem is not item and (
                        linkedItem.productId
                        == linkedProduct.identifier):
                    applyProduct(linkedItem, product)
        self.loadReferenceCaches()
        self.event_generate("<<TicketCatalogChanged>>")
        return True

    def refreshItemRows(self):
        for index, item in enumerate(self.items):
            self.table.item(
                str(index), values=buildTicketItemRow(
                    item, self.ticketDisplayName(item.ticketId),
                    self.projectName(item.projectId),
                    self.materialName(item.materialId, item.projectId)))
        self.loadEditedRows()
        self.updateItemSummary()

    def saveTicketSupplier(self, supplier, updateItems=True):
        item = self.editedItem(self.editorItem)
        ticket = self.tickets.get(item.ticketId)
        if ticket is None: return
        saveTicket(
            self.connection, ticket.identifier,
            ticket.name, supplier, ticket.notes)
        ticket.supplier = supplier
        if updateItems:
            for item in self.items:
                if item.ticketId == ticket.identifier:
                    item.supplier = supplier
        if self.draftItem.concept:
            self.draftItem.supplier = supplier

    def applyProduct(self, event=None):
        if self.editorItem is None: return
        product = self.products.get(self.editor.get())
        if product is None: return
        advance = event is not None and not getattr(self, "keyboardPopupSelection", False)
        self.selectedProductId = product.identifier
        self.editor.set(product.concept)
        try:
            saved = self.finishItemEdit()
        finally:
            self.selectedProductId = None
        if saved and advance:
            display = self.table["displaycolumns"]
            count = len(self.table["columns"]) if display == ("#all",) else len(display)
            columns = [self.table.column(f"#{index}", "id") for index in range(1, count + 1)]
            item = self.lastTableEditItem
            if "units" in columns and self.isEditableItem(item) and revealTableCell(self.table, item, "units"):
                self.startItemEdit(item, "units")
        return saved

    def findTicketProjectItem(self, item, projectId):
        if item.ticketId is None or projectId is None: return None
        materialIds = {material.identifier for material in self.projectMaterials.get(projectId, {}).values()}
        candidates = [
            candidate for candidate in self.ticketItemsForSave(item.ticketId)
            if candidate is not item and candidate.ticketId == item.ticketId
            and candidate.projectId == projectId
            and candidate.materialId in materialIds
            and (item.identifier is None or candidate.identifier != item.identifier)]
        return max(candidates, key=lambda candidate: (
            candidate.identifier if candidate.identifier is not None else float("inf")), default=None)

    def defaultMaterialId(self, item, previous=None):
        materials = list(self.projectMaterials.get(item.projectId, {}).values())
        if not materials: return None
        matching = self.findTicketProjectItem(item, item.projectId)
        if matching is not None: return matching.materialId
        if (item.ticketId is None and previous is not None
                and previous.projectId == item.projectId
                and previous.materialId in {material.identifier for material in materials}):
            return previous.materialId
        productMatches = [material for material in materials
                          if item.productId is not None and material.productId == item.productId]
        return (productMatches[0] if len(productMatches) == 1 else materials[0]).identifier
