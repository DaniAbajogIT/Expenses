import sqlite3
import tkinter as tk
from dataclasses import replace
from decimal import Decimal
from tkinter import messagebox, ttk

from configureToolWindow import configureToolWindow
from createResponsiveToolbar import createResponsiveToolbar
from filterCategoryPopup import (
    bindCategoryPopup, bindComboboxFocusOut, openComboboxPopup)
from filterTable import TableFilter
from formatAmount import formatAmount
from movementItems import (
    Item, loadMovementItems, saveMovementItems, updateItemValue)
from manageProjects import (
    assignmentOptions, saveMovementProject, saveProject)
from manageProducts import (
    productChoices, productRows, saveProduct)
from manageTickets import ensureTicket, loadTicket, saveTicket
from manageSuppliers import supplierNames
from manageUnits import saveUnit, unitNames
from projectTickets.editTicketItems import (
    applyProduct, findLatestProjectItem, resolveProduct)
from projectTickets.ensureTicketCatalog import ensureSupplier
from projectTickets.manageTableEditing import TableEditing
from projectTickets.navigateTableCells import (
    nextEditableCell, revealTableCell)
from projectTickets.checkTicketBudget import confirmTicketBudget


from editMovementItemActions1 import MovementItemsViewActions1Mixin
from editMovementItemActions2 import MovementItemsViewActions2Mixin
from editMovementItemActions3 import MovementItemsViewActions3Mixin

class MovementItemsView(MovementItemsViewActions1Mixin, MovementItemsViewActions2Mixin, MovementItemsViewActions3Mixin, TableEditing):
    editableColumns = ("concept", "magnitude", "supplier", "unitPrice", "units", "project")


from assignMovementProjectActions1 import MovementProjectViewActions1Mixin

class MovementProjectView(MovementProjectViewActions1Mixin):
    pass
