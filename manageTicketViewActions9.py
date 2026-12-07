from tkinter import messagebox
from filterCategoryPopup import categoryText
from manageTickets import ensureTicket, loadTicketById, saveTicket
from movementItems import loadTicketItems
from manageSuppliers import normalizeSupplier
from manageUnits import saveUnit
from projectTickets.editTicketItems import (
    applyProduct, assignProject, assignMaterial, resolveProduct,
    updateTicketItemValue)
from projectTickets.ensureTicketCatalog import ensureSupplier


class TicketsViewActions9Mixin:
    def moveTicketItem(self, item, previousTicketId, unassignMovementId=None):
        with self.connection:
            if unassignMovementId is not None:
                changed = self.connection.execute(
                    "UPDATE tickets SET movementId = NULL WHERE id = ? AND movementId = ?",
                    (item.ticketId, unassignMovementId)).rowcount
                if changed != 1: raise ValueError("The ticket's movement changed. Refresh and try again.")
            changed = self.connection.execute(
                "UPDATE movement_items SET ticketId = ?, units = ?, totalCents = ? "
                "WHERE id = ? AND ticketId = ?",
                (item.ticketId, item.units, item.totalCents(),
                 item.identifier, previousTicketId)).rowcount
            if changed != 1: raise ValueError("The ticket item no longer exists.")
            movementId = None if unassignMovementId is not None else self.tickets[item.ticketId].movementId
            if movementId is not None:
                self.connection.execute(
                    "DELETE FROM project_material_movements WHERE movementId = ?", (movementId,))
                self.connection.execute(
                    "DELETE FROM project_movements WHERE movementId = ?", (movementId,))

    def applyBasicItemEdit(self, editor, item, column, value, event=None):
        if column == "product":
            value = self.applyItemProductEdit(editor, item, value)
        if column == "ticket":
            result = self.applyItemTicketEdit(editor, item, value, event)
            if result is not None: return result
        if column == "project":
            projectId = self.projects.get(value)
            previousProject, previousMaterial = item.projectId, item.materialId
            if self.editorItem == "__new" and projectId != previousProject:
                self.draftMaterialExplicit = False
            unassigned = [candidate for candidate in self.items
                          if candidate is not item and candidate.projectId is None
                          and candidate.materialId is None] if projectId is not None else []
            assignProject(item, projectId, self.items)
            if projectId is not None:
                if projectId == previousProject: item.materialId = previousMaterial
                else: item.materialId = self.defaultMaterialId(item)
                for candidate in unassigned:
                    candidate.materialId = self.defaultMaterialId(candidate)
            if projectId is not None:
                self.defaultProjectId = projectId
            return True, None, value
        if column == "material":
            if self.editorItem == "__new": self.draftMaterialExplicit = True
            if value == "Split":
                materialId = None
            else:
                materials = self.projectMaterials.get(item.projectId, {})
                material = materials.get(value)
                materialId = material.identifier if material else None
            assignMaterial(item, materialId, self.items)
            return True, None, value
        if column == "supplier":
            value = normalizeSupplier(value)
            value = next((name for name in self.suppliers if name.casefold() == value.casefold()), value)
            if not self.confirmNewSupplier(value):
                self.setEditorValue(editor, item.supplier)
                editor.focus_set()
                return False, None, value
            ensureSupplier(self.connection, value, self.suppliers)
        if column == "magnitude":
            saveUnit(self.connection, value)
            if value.casefold() not in {
                    unit.casefold() for unit in self.units}:
                self.units.append(value)
                self.units.sort(key=str.casefold)
        updateTicketItemValue(item, column, value)
        if column == "product": self.offerItemProductCreation(item, value)
        return True, self.linkedProduct(item), value

    def applyItemProductEdit(self, editor, item, value):
        isNewItem = self.editorItem == "__new" and bool(value)
        previous = self.items[-1] if isNewItem and self.items else None
        supplier = item.supplier or (previous.supplier if previous else None)
        if isNewItem: self.applyDefaultTicket(item)
        product = resolveProduct(
            self.productCatalog, self.products,
            self.selectedProductId, value)
        if product is not None:
            applyProduct(item, product)
            if isNewItem and supplier is not None: item.supplier = supplier
            value = product.concept
            self.setEditorValue(editor, value)
        elif isNewItem and supplier is not None:
            item.supplier = supplier
        if value and (
                isNewItem or item.projectId not in self.projects.values()):
            self.applyDefaultAssignment(item, selectFirst=True)
        return value

    def applyItemTicketEdit(self, editor, item, value, event):
        if (self.pendingNewTicket and self.editorItem == "__new"
                and item.ticketId is None and value == self.pendingTicketLabel):
            return True, None, value
        choice = self.resolveItemTicketChoice(item, value)
        ticketId = self.createItemTicketChoice(editor, choice, value, event)
        if ticketId is None: return False, None, value
        self.tickets[ticketId] = loadTicketById(
            self.connection, ticketId)
        ticket = self.tickets[ticketId]
        label = self.ticketDisplayName(ticketId)
        self.ticketLabels[label] = ticketId
        self.ticketPicker.configure(values=(
            self.allMovementsLabel, self.newTicketLabel,
            self.chooseMovementTicketLabel, *self.ticketLabels))
        item.ticketId = ticketId
        if (self.pendingNewTicket and self.editorItem == "__new"
                and not item.concept):
            self.currentTicket = ticket
            self.scopeTicketIds = [ticketId]
            self.items = loadTicketItems(self.connection, ticketId)
            self.ticketChoice.set(label)
            self.pendingNewTicket = False

    def resolveItemTicketChoice(self, item, value):
        choice = self.editorTicketChoices.get(value)
        if choice is None:
            ticketIds = [
                ticketId for ticketId in self.tickets
                if self.ticketDisplayName(ticketId) == value]
            if item.ticketId in ticketIds:
                choice = ("ticket", item.ticketId)
            elif len(ticketIds) == 1:
                choice = ("ticket", ticketIds[0])
            elif ticketIds:
                raise ValueError(
                    "Multiple tickets match. Choose one from the list.")
        if choice is None and value:
            matches = self.ticketSearchNames.get(
                categoryText(value), set())
            if len(matches) > 1:
                raise ValueError(
                    "Multiple movements or tickets match. Choose one from the list.")
            if matches: choice = next(iter(matches))
        return choice

    def createItemTicketChoice(self, editor, choice, value, event):
        if choice is None:
            if not value: raise ValueError("Choose a ticket or movement.")
            if getattr(event, "keysym", None) not in (
                    "Return", "KP_Enter", "Tab"):
                raise ValueError(
                    "Choose a ticket or press Enter or Tab to create one.")
            if not messagebox.askyesno(
                    "Create ticket",
                    f'Create ticket "{value}" without a movement?',
                    parent=self):
                editor.focus_set()
                return None
            ticketId = ensureTicket(self.connection, None)
            saveTicket(self.connection, ticketId, value)
            return ticketId
        if choice[0] == "new":
            if not messagebox.askyesno(
                    "Create ticket",
                    "Create a new ticket without a movement?", parent=self):
                editor.focus_set()
                return None
            return ensureTicket(self.connection, None)
        if choice[0] == "movement":
            return ensureTicket(self.connection, choice[1])
        return choice[1]

    def linkedProduct(self, item):
        return next((
            product for product in self.productCatalog
            if product.identifier == item.productId), None)
