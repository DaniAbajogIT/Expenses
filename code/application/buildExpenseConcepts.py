import tkinter as tk
from datetime import date
from tkinter import font, messagebox, ttk
from createChartControls import createTabToolbar
from createChartHeader import ChartHeader
from createResponsiveToolbar import createResponsiveToolbar
from fitPeriodHeader import PeriodHeader
from filterTable import TableFilter, stripeRows
from manageEditHistory import initializeEditHistory, recordEditHistory
from orderCategories import CategoryTableFilter
from saveMovement import movementLabels, movementTypes
from showDuplicates import createDuplicateTable
from showExpenseCategories import ExpenseCategoryChart
from showMonthlySummary import MonthlyChart, MonthlyTotalsTable
from showProjects import ProjectsView
from showProducts import ProductsView
from showTickets import TicketsView
from showSuppliers import SuppliersView
from showProjectCharts import ProjectChartView
from showCatalogCharts import CatalogChartView
from projectTickets.manageTableEditing import bindPopupReturn



def buildExpenseConceptTable(self):
    categoryRow = buildConceptControls(self)
    conceptsTableFrame = buildConceptTable(self, categoryRow)
    buildConceptCategoryEditor(self)
    bindConceptTableActions(self, categoryRow, conceptsTableFrame)


def buildConceptControls(self):
    categoryRow = createTabToolbar(self.uniqueFrame)
    self.uniqueFrame.tabControls = categoryRow
    self.categoryValue = tk.StringVar()
    ttk.Button(
        categoryRow, text="Load file...",
        command=lambda: self.importCategoryReference(True)).pack(
        side="left", padx=(0, 4))
    ttk.Button(categoryRow, text="Reduce concepts...",
               command=self.openConceptRules).pack(side="left", padx=(0, 4))
    ttk.Button(
        categoryRow, text="Select all",
        command=lambda: self.conceptsTable.selection_set(
            self.conceptsTable.get_children())).pack(
                side="left", padx=(0, 4))
    self.reducedConcepts = tk.BooleanVar(value=True)
    self.activeReducedConcepts = True
    self.reducedConceptsOption = ttk.Checkbutton(categoryRow, text="Reduced", variable=self.reducedConcepts, command=self.changeConceptMode)
    self.reducedConceptsOption.pack(side="left", padx=(8, 0))
    self.conceptsCount = tk.StringVar(value=" |  Concepts: 0")
    ttk.Label(categoryRow, textvariable=self.conceptsCount).pack(side="left", padx=(8, 0))
    self.uncategorizedCount = tk.StringVar(value=" |  Uncategorized: 0")
    ttk.Label(categoryRow, textvariable=self.uncategorizedCount).pack(side="left", padx=(8, 0))
    return categoryRow


def buildConceptTable(self, categoryRow):
    conceptsTableFrame = ttk.Frame(self.uniqueFrame)
    conceptsTableFrame.pack(fill="both", expand=True)
    self.conceptsTable = ttk.Treeview(
        conceptsTableFrame,
        columns=("description", "category", "used"),
        show="headings", selectmode="extended")
    self.incomeConceptFont = font.Font(
        root=self.window, font=("TkDefaultFont", 9, "bold"))
    self.conceptsTable.tag_configure(
        "incomeConcept", font=self.incomeConceptFont)
    self.conceptsFilter = TableFilter(self.uniqueFrame, self.conceptsTable)
    self.conceptsFilter.copyColumns = (
        "description", "category")
    self.conceptsFilter.copyTitles = {
        "description": "Concept"}
    self.conceptsFilter.showCompactSummary(
        categoryRow, showItems=False, separator=True)
    self.conceptsFilter.controls.pack_forget()
    self.conceptsFilter.onChange = self.updateConceptCount
    for column, title in (
            ("description", "Description"),
            ("category", "Category"),
            ("used", "Used")):
        self.conceptsTable.heading(column, text=title)
        self.conceptsTable.column(
            column, width=250 if column != "used" else 80)
    return conceptsTableFrame


def buildConceptCategoryEditor(self):
    self.categoryEntry = ttk.Combobox(self.conceptsTable, textvariable=self.categoryValue)
    self.categoryEntry.bind("<KeyRelease>", self.filterCategoryChoices)
    self.categoryEntry.bind("<Return>", lambda event: self.moveConceptEdit("category"))
    self.categoryEntry.bind("<KP_Enter>", lambda event: self.moveConceptEdit("category"))
    self.categoryEntry.bind("<Tab>", lambda event: self.moveConceptEdit("category"))
    bindPopupReturn(self.categoryEntry, lambda: self.moveConceptEdit("category"))
    popup = self.categoryEntry.tk.call("ttk::combobox::PopdownWindow", self.categoryEntry)
    # Keep typing in the entry instead of letting Tk focus the popup list.
    self.categoryEntry.tk.call("bind", f"{popup}.f.l", "<Map>", f"focus -force {self.categoryEntry}; break")
    self.categoryEntry.bind("<Escape>", self.cancelCategoryEdit)
    self.categoryEntry.bind("<FocusOut>", self.categoryFocusOut)
    self.categoryEntry.bind(
        "<<ComboboxSelected>>", self.finishCategoryAndMove)
    self.categoryEntry.bind("<<Copy>>", self.copyConceptCategory)
    self.categoryEntry.bind("<<Paste>>", self.pasteConceptCategory)
    self.categoryEntry.bind(
        "<Down>", lambda event: self.moveEditedConcept(1))
    self.categoryEntry.bind(
        "<Up>", lambda event: self.moveEditedConcept(-1))
    self.conceptCopyColumn = "description"


def bindConceptTableActions(self, categoryRow, conceptsTableFrame):
    self.conceptsTable.bind("<<Paste>>", self.pasteConceptCategory)
    self.conceptsTable.bind("<Button-1>", self.editCategory, add="+")
    self.conceptsTable.bind("<Double-Button-1>", self.editCategory, add="+")
    self.conceptsTable.bind("<Down>", lambda event: self.moveConcept(1))
    self.conceptsTable.bind("<Up>", lambda event: self.moveConcept(-1))
    self.conceptsTable.bind("<MouseWheel>", self.finishCategoryEdit, add="+")
    self.conceptsTable.bind("<Motion>", self.scheduleConceptMovements)
    self.conceptsTable.bind("<Button-3>", self.showConceptMovements)
    self.conceptsTable.bind("<Leave>", self.hideConceptMovements)
    conceptsScroll = ttk.Scrollbar(conceptsTableFrame, orient="vertical", command=self.conceptsTable.yview)
    self.conceptsTable.configure(yscrollcommand=conceptsScroll.set)
    self.conceptsTable.grid(row=0, column=0, sticky="nsew")
    conceptsScroll.grid(row=0, column=1, sticky="ns")
    conceptsTableFrame.rowconfigure(0, weight=1)
    conceptsTableFrame.columnconfigure(0, weight=1)
    self.conceptSelected = None
    self.conceptEditSelection = []
    self.conceptConnection = None
    self.conceptItems = {}
    self.conceptMembers = {}
    self.reducedConceptMembers = {}
    self.conceptMovementIds = {}
    self.allMovements = []
    self.conceptInitialValue = ""
    self.conceptTextEditor = ttk.Entry(self.conceptsTable)
    self.conceptTextEdit = None
    self.conceptTextEditor.bind("<Return>", lambda event: self.moveConceptEdit("description"))
    self.conceptTextEditor.bind("<KP_Enter>", lambda event: self.moveConceptEdit("description"))
    self.conceptTextEditor.bind("<Tab>", lambda event: self.moveConceptEdit("description"))
    self.conceptTextEditor.bind(
        "<Down>", lambda event: self.moveEditedConcept(1))
    self.conceptTextEditor.bind(
        "<Up>", lambda event: self.moveEditedConcept(-1))
    self.conceptTextEditor.bind("<Escape>", self.cancelConceptTextEdit)
    self.conceptTextEditor.bind("<FocusOut>", lambda event: self.finishConceptTextEdit())
    self.categories = {}
    self.conceptTooltip = None
    self.conceptTooltipAfter = None
    self.conceptsTable.bind(
        "<<TreeviewSelect>>", self.selectConcept, add="+")
