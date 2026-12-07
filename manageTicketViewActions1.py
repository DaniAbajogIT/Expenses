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
from manageWidgetCallbacks import clearWidgetAfter


class TicketsViewActions1Mixin:
    def __init__(
            self, parent, connection, onChange, onMaterialOpen=None,
            onReferenceOpen=None, deferRefresh=False):
        super().__init__(parent)
        self.connection = connection
        self.onChange = onChange
        self.onMaterialOpen = onMaterialOpen
        self.onReferenceOpen = onReferenceOpen
        self.initializeTicketState()
        controls = self.buildTicketControls()
        self.buildTicketTable(controls)
        self.bindTicketActions()
        if not deferRefresh: self.refresh()

    def initializeTicketState(self):
        self.tickets = {}
        self.ticketLabels = {}
        self.currentTicket = None
        self.pendingNewTicket = False
        self.ticketProjectId = None
        self.ticketMaterialId = None
        self.ticketSupplierScope = None
        self.ticketChartScope = None
        self.ticketAllMovements = False
        self.scopeTicketIds = []
        self.items = []
        self.draftItem = Item()
        self.draftMaterialExplicit = False
        self.clearedDraftScope = None
        self.defaultProjectId = None
        self.projects = {}
        self.projectMaterials = {}
        self.products = {}
        self.productCatalog = []
        self.productsByName = {}
        self.ticketCreatedProductIds = set()
        self.suppliers = []
        self.units = []
        self.editor = None
        self.editorItem = self.editorColumn = None
        self.finishingItemEdit = False
        self.selectedProductId = None
        self.popupSchedule = None
        self.itemEditSchedule = None
        self.itemColumn = "product"

    def buildTicketControls(self):
        controls = createTabToolbar(self, pady=(0, 6))
        self.tabControls = controls
        self.ticketChoice = tk.StringVar()
        self.ticketPicker = ttk.Combobox(
            controls, textvariable=self.ticketChoice,
            width=32)
        self.ticketPicker.pack(
            side="left")
        self.ticketPicker.bind(
            "<<ComboboxSelected>>", self.selectTicket)
        self.ticketPicker.bind("<Return>", self.selectTicket)
        ttk.Button(
            controls, text="New ticket",
            command=self.openNewTicket).pack(
                side="left", padx=(8, 0))
        ttk.Button(
            controls, text="Delete ticket",
            command=self.deleteSelected).pack(
                side="left", padx=(6, 0))
        ttk.Button(
            controls, text="Delete items",
            command=self.deleteItems).pack(
                side="left", padx=(6, 0))
        ttk.Button(
            controls, text="Assign movement",
            command=self.assignCurrentTicketMovement).pack(
                side="left", padx=(6, 0))
        ttk.Button(
            controls, text="Unassign movement",
            command=self.unassignCurrentTicketMovement).pack(
                side="left", padx=(6, 0))
        self.itemSummary = tk.StringVar()
        ttk.Label(
            controls, textvariable=self.itemSummary).pack(
                side="left", padx=(12, 0))
        return controls

    def buildTicketTable(self, controls):
        self.table = ttk.Treeview(
            self, columns=(
                "ticket", "product", "units", "supplier",
                "magnitude", "unitPrice", "total", "project",
                "material"),
            show="headings", selectmode="extended")
        for column, title, width in (
                ("ticket", "Ticket", 210),
                ("product", "Product", 260),
                ("units", "Quantity", 70),
                ("supplier", "Supplier", 150),
                ("magnitude", "Unit", 100),
                ("unitPrice", "Price / unit", 105),
                ("total", "Total", 105),
                ("project", "Project", 190),
                ("material", "Material", 190)):
            self.table.heading(column, text=title)
            self.table.column(
                column, width=width,
                anchor="e" if column in (
                    "unitPrice", "units", "total") else "w")
        self.table.pack(fill="both", expand=True)
        self.tableFilter = TableFilter(self, self.table)
        self.tableFilter.controls.pack_forget()
        self.tableFilter.showTableCompactSummary(controls)
        self.tableFilter.onChange = self.notifyTicketItemsChanged

    def bindTicketActions(self):
        self.table.bind("<<TreeviewSelect>>", self.notifyTicketItemsChanged, add="+")
        self.table.bind("<Button-1>", self.selectItemColumn)
        self.table.bind("<Double-Button-1>", self.editItemAt)
        self.table.bind(
            "<ButtonRelease-1>", self.editItemAt, add="+")
        self.table.bind("<Return>", self.editItemSelection)
        self.table.bind("<Button-3>", self.openMenu)
        self.bind(
            "<Destroy>", self.cancelPopupSchedule, add="+")
        self.bind(
            "<Destroy>", self.cancelItemEditSchedule, add="+")

    def cancelPopupSchedule(self, event=None):
        if event is not None and event.widget is not self: return
        clearWidgetAfter(self, self, "popupSchedule")

    def cancelItemEditSchedule(self, event=None):
        if event is not None and event.widget is not self: return
        clearWidgetAfter(self, self, "itemEditSchedule")
