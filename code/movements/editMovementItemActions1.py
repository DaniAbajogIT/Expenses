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
from projectTickets.checkTicketBudget import confirmTicketBudget


class MovementItemsViewActions1Mixin:
    def __init__(self, parent, connection, movementId, onSave):
        self.window = tk.Toplevel(parent)
        configureToolWindow(
            self.window, "Ticket", "1100x650")
        self.window.transient(parent)
        self.connection = connection
        self.movementId = movementId
        self.onSave = onSave
        movement = connection.execute(
            "SELECT date, description, cents FROM movements WHERE id = ?",
            (movementId,)).fetchone()
        if movement is None:
            self.window.destroy()
            messagebox.showerror(
                "Movement items", "The movement no longer exists.",
                parent=parent)
            return
        ticketId = ensureTicket(connection, movementId)
        self.ticket = loadTicket(connection, movementId)
        self.items = loadMovementItems(connection, movementId)
        self.draftItem = Item(supplier=self.ticket.supplier)
        self.movementCents = movement[2]
        self.projects = assignmentOptions(connection)
        self.products = productChoices(productRows(connection))
        self.suppliers = supplierNames(connection)
        self.units = unitNames(connection)
        frame = ttk.Frame(self.window, padding=10)
        frame.pack(fill="both", expand=True)
        self.window.title(f"Ticket #{ticketId}")
        self.buildTicketDetails(frame, movement)
        self.buildItemsTable(frame)
        self.buildTicketFooter(frame)
        self.render()

    def buildTicketDetails(self, frame, movement):
        details = ttk.Frame(frame)
        details.pack(fill="x", pady=(0, 6))
        self.ticketName = tk.StringVar(value=self.ticket.name)
        self.ticketSupplier = tk.StringVar(value=self.ticket.supplier)
        for column, (label, variable, width) in enumerate((
                ("Ticket", self.ticketName, 34),
                ("Supplier", self.ticketSupplier, 24))):
            ttk.Label(details, text=label).grid(
                row=0, column=column * 2, sticky="w", padx=(0, 5))
            field = (
                ttk.Combobox(
                    details, textvariable=variable,
                    values=self.suppliers, width=width)
                if variable is self.ticketSupplier
                else ttk.Entry(
                    details, textvariable=variable, width=width))
            field.grid(
                row=1, column=column * 2, sticky="ew",
                padx=(0, 12))
            if variable is self.ticketSupplier:
                self.ticketSupplierField = field
        details.columnconfigure(2, weight=1)
        ttk.Label(
            details,
            text=f"{movement[0]} | {movement[1]} | "
                 f"Movement #{self.movementId}").grid(
                     row=2, column=0, columnspan=5, sticky="w", pady=(5, 0))

    def buildItemsTable(self, frame):
        controls = createResponsiveToolbar(frame, pady=(0, 6))
        ttk.Button(
            controls, text="Delete selected",
            command=self.deleteItems).pack(side="left", padx=(6, 0))
        self.movementSummary = tk.StringVar()
        ttk.Label(
            controls, textvariable=self.movementSummary).pack(
                side="left", padx=(12, 0))
        columns = (
            "concept", "magnitude", "supplier", "unitPrice", "units",
            "total", "project")
        self.table = ttk.Treeview(
            frame, columns=columns, show="headings",
            selectmode="extended")
        for column, title, width in (
                ("concept", "Concept", 290),
                ("magnitude", "Unit", 120),
                ("supplier", "Supplier", 180),
                ("unitPrice", "Price / unit", 110),
                ("units", "Units", 80),
                ("total", "Total", 110),
                ("project", "Project / Material", 240)):
            self.table.heading(column, text=title)
            self.table.column(
                column, width=width,
                anchor="e" if column in (
                    "unitPrice", "units", "total") else "w")
        self.table.pack(fill="both", expand=True)
        self.tableFilter = TableFilter(frame, self.table)
        self.tableFilter.controls.pack_forget()
        self.tableFilter.pinnedItems.add("__new")
        self.table.bind("<Double-Button-1>", self.editCell)
        self.table.bind("<Button-3>", self.openItemMenu)
        self.editor = None
        self.editorItem = None
        self.editorColumn = None

    def buildTicketFooter(self, frame):
        notesFrame = ttk.Frame(frame)
        notesFrame.pack(fill="x", pady=(6, 0))
        ttk.Label(notesFrame, text="Notes").pack(anchor="w")
        self.ticketNotes = tk.Text(notesFrame, height=3, wrap="word")
        self.ticketNotes.insert("1.0", self.ticket.notes)
        self.ticketNotes.pack(fill="x")
        footer = ttk.Frame(frame)
        footer.pack(fill="x", pady=(8, 0))
        ttk.Button(
            footer, text="Cancel",
            command=self.window.destroy).pack(side="right")
        ttk.Button(
            footer, text="Save ticket",
            command=self.save).pack(side="right", padx=(0, 8))

    def projectName(self, projectId, materialId=None):
        projectId = projectId or (
            materialId and self.connection.execute(
                "SELECT projectId FROM project_materials WHERE id = ?",
                (materialId,)).fetchone())
        if isinstance(projectId, tuple): projectId = projectId[0]
        if projectId is None: return ""
        return next((
            label for label, identifier in self.projects.items()
            if identifier == projectId), "Unknown")

    def render(self):
        self.tableFilter.clear(notify=False)
        for index, item in enumerate(self.items):
            self.table.insert(
                "", "end", iid=str(index),
                values=(
                    item.concept, item.magnitude,
                    item.supplier,
                    formatAmount(item.unitPriceCents),
                    item.units, formatAmount(item.totalCents()),
                    self.projectName(
                        item.projectId, item.materialId)))
        self.table.insert(
            "", "end", iid="__new",
            values=("", "", "", "", "", "", ""),
            tags=("__new_item",))
        self.table.tag_configure(
            "__new_item", background="#eef6ee")
        self.tableFilter.load()
        self.updateSummary()
