import sqlite3
import tkinter as tk
from copy import deepcopy
from decimal import Decimal
from tkinter import messagebox, ttk

from createChartControls import createTabToolbar
from filterCategoryPopup import (
    bindCategoryPopup, categoryText, finishPopupFocus,
    openComboboxPopup)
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


from manageTicketViewActions1 import TicketsViewActions1Mixin
from manageTicketViewActions2 import TicketsViewActions2Mixin
from manageTicketViewActions3 import TicketsViewActions3Mixin
from manageTicketViewActions4 import TicketsViewActions4Mixin
from manageTicketViewActions5 import TicketsViewActions5Mixin
from manageTicketViewActions6 import TicketsViewActions6Mixin
from manageTicketViewActions7 import TicketsViewActions7Mixin
from manageTicketViewActions8 import TicketsViewActions8Mixin
from manageTicketViewActions9 import TicketsViewActions9Mixin
from manageTicketViewActions10 import TicketsViewActions10Mixin
from manageTicketViewActions11 import TicketsViewActions11Mixin

class TicketsView(TicketsViewActions1Mixin, TicketsViewActions2Mixin, TicketsViewActions3Mixin, TicketsViewActions4Mixin, TicketsViewActions5Mixin, TicketsViewActions6Mixin, TicketsViewActions7Mixin, TicketsViewActions8Mixin, TicketsViewActions9Mixin, TicketsViewActions10Mixin, TicketsViewActions11Mixin, TableEditing, ttk.Frame):
    editableColumns = ("ticket", "product", "units", "supplier", "magnitude", "unitPrice", "project", "material")
    newTicketLabel = "New..."
    newTicketChoiceLabel = "New ticket..."
    pendingTicketLabel = "New ticket | No movement"
    chooseMovementTicketLabel = "Choose movement..."
    allMovementsLabel = "All"
