import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk

from createChartControls import createTabToolbar
from filterCategoryPopup import (
    bindCategoryPopup, finishPopupFocus, openComboboxPopup)
from filterTable import TableFilter
from formatAmount import formatAmount
from manageProducts import productChoiceLabel, productRows
from manageProjects import (
    deleteMaterial, enableProjectBudget, materialRows, saveMaterial,
    saveMaterialOrder)
from projectTickets.createProjectOrderChoice import createProjectOrderChoice, materialOrderNames
from projectTickets.bindSearchPopup import bindSearchPopup
from projectTickets.manageTableEditing import TableEditing, guardTableEdit
from projectTickets.navigateTableCells import (
    nextEditableCell, revealTableCell)
from projectTickets.showProgressCells import (
    clearProgressCells, createProgressCell, drawProgressCells)
from projectTickets.loadProjectData import isProjectPhase
from bindClassMixins import bindClassMixins
from editProjectMaterials import EditProjectMaterialsMixin
from deleteProjectMaterials import DeleteProjectMaterialsMixin
from renderProjectMaterialProgress import RenderProjectMaterialProgressMixin

class ProjectMaterialsView(EditProjectMaterialsMixin, DeleteProjectMaterialsMixin, RenderProjectMaterialProgressMixin, TableEditing, ttk.Frame):
    editableColumns = ("material", "budget", "quantity", "units", "progress")
    navigationColumns = ("material", "budget")
    draftEntryColumn = "material"
    def __init__(self, parent, connection, projectId, onChange, onOpenTickets=None):
        super().__init__(parent, padding=8)
        self.connection = connection
        self.projectId = projectId
        self.onChange = onChange
        self.onOpenTickets = onOpenTickets
        self.editor = None
        self.editorItem = self.editorColumn = None
        self.finishingEdit = False
        self.progressCells = []
        self.progressSchedule = None
        self.draggedMaterial = self.dragMaterialY = None
        self.dragMaterialMoved = False
        self.productByName = {}
        self.productByChoice = {}
        controls = createTabToolbar(self, pady=(0, 4))
        self.tabControls = controls
        ttk.Button(controls, text="New material...", command=self.createNewMaterial).pack(side="left", padx=(0, 6))
        ttk.Button(controls, text="Delete materials", command=self.deleteSelected).pack(side="left")
        self.orderChoice = createProjectOrderChoice(controls, self.changeOrder)
        self.orderChoice.set("OrderByTime")
        self.appliedOrder = "ByTime"
        self.summary = tk.StringVar()
        ttk.Label(controls, textvariable=self.summary).pack(side="left", padx=(12, 0))
        self.table = ttk.Treeview(self, columns=("material", "budget", "quantity", "unitPrice", "units", "wasted", "remaining", "spentPercent", "progress", "lines"), show="headings", selectmode="extended")
        for column, title, width in (("material", "Phase / Material / Product", 220), ("budget", "Budget", 105), ("quantity", "Quantity", 85), ("unitPrice", "Price / unit", 95), ("units", "Units", 75), ("wasted", "Spent", 105), ("remaining", "Remaining", 105), ("spentPercent", "% Spent", 80), ("progress", "Progress", 85), ("lines", "Items", 60)):
            self.table.heading(column, text=title)
            self.table.column(column, width=width, anchor="e" if column in ("quantity", "unitPrice", "budget", "wasted", "remaining", "spentPercent", "progress", "lines") else "w")
        self.table.pack(fill="both", expand=True)
        self.tableFilter = TableFilter(self, self.table)
        self.tableFilter.controls.pack_forget()
        self.tableFilter.showTableCompactSummary(controls)
        self.table.bind("<Double-Button-1>", self.editAt)
        self.table.bind(
            "<ButtonRelease-1>", self.editNewAt, add="+")
        self.table.bind("<Return>", self.editSelection)
        self.table.bind("<Button-1>", self.startMaterialDrag)
        self.table.bind("<B1-Motion>", self.dragMaterial)
        self.table.bind("<ButtonRelease-1>", self.finishMaterialDrag, add="+")
        self.table.bind("<Button-3>", self.openMenu)
        self.bind("<Map>", self.scheduleProgressCells, add="+")
        self.bind("<Destroy>", self.cancelProgressSchedule, add="+")
        for event in ("<Configure>", "<ButtonRelease-1>", "<MouseWheel>"):
            self.table.bind(event, self.scheduleProgressCells, add="+")
        self.refresh()
















    def refresh(self):
        if self.editor is not None: return
        clearProgressCells(self)
        self.tableFilter.clear(notify=False)
        project = self.connection.execute("SELECT estimatedCents FROM projects WHERE id = ?", (self.projectId,)).fetchone()
        projectBudget = project[0] if project else 0
        rows = materialRows(self.connection, self.projectId)
        products = productRows(self.connection)
        self.productByName = {
            product.name.casefold(): product for product in products}
        self.productByChoice = {
            productChoiceLabel(product): product
            for product in products}
        if self.appliedOrder == "ByStatus":
            rows.sort(key=lambda material: material.status == "Closed")
        for material in rows:
            unitPrice = material.unitPriceCents
            if material.productId is None and material.totalUnits:
                try:
                    quantity = abs(float(
                        material.totalUnits.replace(",", ".")))
                    unitPrice = round(material.budgetCents / quantity) if quantity else 0
                except ValueError:
                    unitPrice = 0
            quantity = material.days if isProjectPhase(material.name) else material.totalUnits
            unit = "days" if isProjectPhase(material.name) else material.magnitude
            values = (material.name, formatAmount(material.budgetCents), quantity, formatAmount(unitPrice), unit, formatAmount(material.spentCents), formatAmount(material.remainingCents), f"{material.spentCents * 100 / material.budgetCents:.1f}%" if material.budgetCents else "0%", f"{material.progress}%", material.itemCount)
            self.table.insert("", "end", iid=str(material.identifier), values=values, tags=("over",) if material.spentCents > material.budgetCents else ())
        self.ensureDraftRow()
        self.table.tag_configure("over", foreground="#b42318")
        self.loadEditedRows()
        phases = sum(isProjectPhase(material.name) for material in rows)
        self.summary.set(
            f"Phases: {phases} | Materials: {len(rows) - phases}"
            f" | Project budget: {formatAmount(projectBudget)} | New row")
        self.scheduleProgressCells()



bindClassMixins(ProjectMaterialsView, globals())







