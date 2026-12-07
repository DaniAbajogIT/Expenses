import sqlite3
from tkinter import messagebox, ttk
from manageTickets import ensureTicket, loadTicketById
from projectTickets.loadProjectData import materialChoices
from projectTickets.checkTicketBudget import confirmTicketBudget


class TicketsViewActions8Mixin:
    def finishItemEditAction(self, event=None):
        self.cancelPopupSchedule()
        editor, identifier, column = (
            self.editor, self.editorItem, self.editorColumn)
        if column in ("product", "ticket", "supplier") and isinstance(editor, ttk.Combobox):
            editor.tk.call("ttk::combobox::Unpost", editor)
        value = editor.get().strip()
        item = self.editedItem(identifier)
        linkedProduct = next((
            product for product in self.productCatalog
            if product.identifier == item.productId), None)
        previousSupplier = item.supplier
        previousTicketId = item.ticketId
        hasPreviousItems = bool(self.items)
        state = {"createdTicketId": None}
        unassignTicketId = unassignMovementId = None
        try:
            applied, linkedProduct, value = self.applyBasicItemEdit(
                editor, item, column, value, event)
            if not applied: return False
            preserveSplit = (
                item.materialId is None and bool(self.projectMaterials.get(item.projectId))
                and identifier == "__new" and self.draftMaterialExplicit)
            autoAssignMaterial = (
                not preserveSplit and identifier == "__new"
                and not hasPreviousItems and column != "project")
            if item.concept and column in ("product", "units", "unitPrice", "project", "material", "ticket"):
                decision = self.fitItemToTicket(item)
                if decision == "cancel": editor.focus_set(); return False
                if decision == "unassign":
                    unassignTicketId = item.ticketId
                    unassignMovementId = self.tickets[item.ticketId].movementId
                ticketIds = tuple(filter(None, dict.fromkeys((previousTicketId, item.ticketId))))
                proposedItems = [
                    candidate for ticketId in ticketIds
                    for candidate in self.ticketItemsForSave(ticketId)]
                if identifier == "__new": proposedItems.append(item)
                if not confirmTicketBudget(
                        self.connection, self, ticketIds, proposedItems,
                        autoAssignMaterial=autoAssignMaterial):
                    editor.focus_set()
                    return False
            if not self.syncLinkedProduct(
                    editor, item, column, linkedProduct,
                    previousSupplier):
                return False
            itemTicket = self.tickets.get(item.ticketId)
            if (column == "supplier" or (
                    itemTicket is not None
                    and not itemTicket.supplier and item.supplier)):
                self.saveTicketSupplier(item.supplier, column == "supplier")
            if identifier != "__new" and not item.concept:
                raise ValueError("Every ticket item needs a product.")
            variousItem = (
                item if identifier == "__new" and item.concept and self.draftMaterialExplicit
                and item.projectId is not None and item.materialId is None
                and not self.projectMaterials.get(item.projectId) else None)
            persisted = self.persistEditedItem(
                editor, item, identifier, column, previousTicketId,
                autoAssignMaterial, variousItem, unassignTicketId,
                unassignMovementId, state)
            if persisted is False: return False
            unassignTicketId, unassignMovementId = persisted
        except (sqlite3.Error, ValueError) as error:
            error = self.discardEmptyTicketEdit(
                error, state["createdTicketId"])
            messagebox.showerror(
                "Ticket item failed", str(error), parent=self)
            editor.focus_set()
            return False
        if identifier == "__new" and (value or item.ticketId is not None):
            self.clearedDraftScope = None
        self.closeTableEditor()
        if item.concept:
            if unassignTicketId is not None:
                self.refresh()
            elif (identifier == "__new"
                    or (self.ticketAllMovements and column == "ticket" and previousTicketId != item.ticketId)):
                self.renderItems()
            else:
                self.refreshItemRows()
            self.scheduleTableChange()
        else:
            self.renderItems()
        self.lastTableEditItem = next(
            (str(index) for index, candidate in enumerate(self.items)
             if candidate is item or (item.identifier is not None and candidate.identifier == item.identifier)),
            "__new" if identifier == "__new" else identifier)
        return True

    def persistEditedItem(
            self, editor, item, identifier, column, previousTicketId,
            autoAssignMaterial, variousItem, unassignTicketId,
            unassignMovementId, state):
        if identifier == "__new" and item.concept:
            if item.ticketId is None and (
                    self.pendingNewTicket or not self.tickets):
                ticketId = ensureTicket(self.connection, None)
                state["createdTicketId"] = ticketId
                self.activateCreatedTicket(ticketId, item)
            if item.ticketId is None:
                raise ValueError("Choose a ticket for this item.")
            self.items.append(item)
            self.draftItem = self.newDraftItem()
        if item.concept and unassignTicketId is None:
            decision = self.fitItemToTicket(item)
            if decision == "cancel": editor.focus_set(); return False
            if decision == "unassign":
                unassignTicketId = item.ticketId
                unassignMovementId = self.tickets[item.ticketId].movementId
        if not item.concept: return unassignTicketId, unassignMovementId
        if (column == "ticket" and identifier != "__new"
                and previousTicketId != item.ticketId):
            self.moveTicketItem(
                item, previousTicketId, unassignMovementId)
        else:
            self.saveScopeItems(
                filter(None, (previousTicketId, item.ticketId)),
                autoAssignMaterial=autoAssignMaterial,
                variousItem=variousItem,
                unassignTicketId=unassignTicketId,
                unassignMovementId=unassignMovementId)
        self.projectMaterials = {
            projectId: materialChoices(self.connection, projectId)
            for projectId in self.projects.values()}
        self.pendingNewTicket = False
        if self.ticketChartScope is not None and item.identifier is not None:
            label, itemIds = self.ticketChartScope
            self.ticketChartScope = (
                label, itemIds | {item.identifier})
        return unassignTicketId, unassignMovementId

    def activateCreatedTicket(self, ticketId, item):
        self.currentTicket = loadTicketById(
            self.connection, ticketId)
        self.ticketProjectId = self.ticketMaterialId = None
        self.ticketSupplierScope = self.ticketChartScope = None
        self.ticketAllMovements = False
        self.tickets[ticketId] = self.currentTicket
        label = self.ticketDisplayName(ticketId)
        self.ticketLabels[label] = ticketId
        self.ticketPicker.configure(values=(
            self.allMovementsLabel, self.newTicketLabel,
            self.chooseMovementTicketLabel, *self.ticketLabels))
        self.ticketChoice.set(label)
        self.scopeTicketIds = [ticketId]
        item.ticketId = ticketId
        if item.supplier: self.saveTicketSupplier(item.supplier, False)

    def discardEmptyTicketEdit(self, error, ticketId):
        if ticketId is None: return error
        try:
            with self.connection:
                removed = self.connection.execute(
                    "DELETE FROM tickets WHERE id = ? "
                    "AND movementId IS NULL AND NOT EXISTS "
                    "(SELECT 1 FROM movement_items WHERE ticketId = ?)",
                    (ticketId, ticketId)).rowcount
            if not removed: return error
            self.tickets.pop(ticketId, None)
            self.ticketLabels = {
                label: identifier
                for label, identifier in self.ticketLabels.items()
                if identifier != ticketId}
            self.ticketPicker.configure(values=(
                self.allMovementsLabel, self.newTicketLabel,
                self.chooseMovementTicketLabel, *self.ticketLabels))
            self.currentTicket = None
            self.scopeTicketIds = []
            self.ticketChoice.set(self.pendingTicketLabel)
            self.pendingNewTicket = True
            return error
        except sqlite3.Error as cleanupError:
            return ValueError(
                f"{error}\nCould not discard empty ticket: {cleanupError}")
