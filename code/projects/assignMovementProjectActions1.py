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
from editMovementItemActions1 import MovementItemsViewActions1Mixin
from editMovementItemActions2 import MovementItemsViewActions2Mixin
from editMovementItemActions3 import MovementItemsViewActions3Mixin


class MovementProjectViewActions1Mixin:
    def __init__(self, parent, connection, movementId, onSave):
        self.window = tk.Toplevel(parent)
        configureToolWindow(
            self.window, "Add to project", "560x180")
        self.window.transient(parent)
        self.connection = connection
        self.movementId = movementId
        self.onSave = onSave
        projects = assignmentOptions(connection)
        current = connection.execute(
            "SELECT COALESCE(pm.projectId, material.projectId) "
            "FROM movements m "
            "LEFT JOIN project_movements pm ON pm.movementId = m.id "
            "LEFT JOIN project_material_movements pbm "
            "ON pbm.movementId = m.id "
            "LEFT JOIN project_materials material "
            "ON material.id = pbm.materialId WHERE m.id = ?",
            (movementId,)).fetchone()
        currentLabel = next((
            label for label, value in projects.items()
            if value == (current[0] if current else None)), "") if current else ""
        frame = ttk.Frame(self.window, padding=12)
        frame.pack(fill="both", expand=True)
        ttk.Label(
            frame, text="Project").pack(
                anchor="w")
        choice = tk.StringVar(value=currentLabel)
        picker = ttk.Combobox(
            frame, textvariable=choice, values=tuple(projects))
        picker.pack(fill="x", pady=(6, 12))

        def save():
            value = choice.get().strip()
            assignment = projects.get(value)
            if assignment is None and value:
                if not messagebox.askyesno(
                        "Create project",
                        f'Create project "{value}" and assign movement '
                        f"#{movementId}?",
                        parent=self.window):
                    return
                assignment = (
                    saveProject(connection, value))
            projectId = assignment
            try:
                saveMovementProject(
                    connection, movementId, projectId)
            except sqlite3.Error as error:
                messagebox.showerror(
                    "Add to project failed", str(error), parent=self.window)
                return
            self.window.destroy()
            self.onSave()

        actions = ttk.Frame(frame)
        actions.pack(fill="x")
        ttk.Button(actions, text="Clear", command=lambda: choice.set("")).pack(
            side="left")
        ttk.Button(actions, text="Cancel", command=self.window.destroy).pack(
            side="right")
        ttk.Button(actions, text="Save", command=save).pack(
            side="right", padx=(0, 8))
