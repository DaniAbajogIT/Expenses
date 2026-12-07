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



def bindMovementEditors(self):
    self.movementCategoryEdit = None
    self.movementCategoryCell = None
    self.movementCategoryFocused = False
    self.movementCategoryPopup = False
    self.originalConceptTooltip = None
    self.movementCategoryEditors = {}
    self.movementConceptEditors = {}
    self.movementAmountEditors = {}
    self.movementConceptEdit = None
    self.movementAmountEdit = None
    for table in (self.table, self.duplicatesTable):
        editor = ttk.Combobox(table)
        self.movementCategoryEditors[table] = editor
        table.bind("<Button-1>", self.selectMovementCategoryCell, add="+")
        table.bind("<Double-Button-1>", self.editMovementCategory, add="+")
        table.bind("<Double-Button-1>", self.editMovementConcept, add="+")
        table.bind("<Double-Button-1>", self.editMovementAmount, add="+")
        table.bind("<Button-3>", self.showOriginalConceptMenu, add="+")
        table.bind(
            "<Motion>", self.showOriginalMovementConcept, add="+")
        table.bind(
            "<Leave>", self.hideOriginalMovementConcept, add="+")
        table.bind("<KeyPress>", self.typeMovementCategory, add="+")
        editor.bind("<KeyRelease>", self.filterCategoryChoices)
        editor.bind("<Return>", lambda event: self.moveMovementEdit("category"))
        editor.bind("<KP_Enter>", lambda event: self.moveMovementEdit("category"))
        editor.bind("<Tab>", lambda event: self.moveMovementEdit("category"))
        bindPopupReturn(editor, lambda: self.moveMovementEdit("category"))
        editor.bind("<Escape>", self.cancelMovementCategoryEdit)
        editor.bind("<FocusIn>", self.movementCategoryFocusIn)
        editor.bind("<FocusOut>", self.movementCategoryFocusOut)
        editor.bind("<<ComboboxSelected>>", self.finishMovementCategoryEdit)
        conceptEditor = ttk.Entry(table)
        self.movementConceptEditors[table] = conceptEditor
        conceptEditor.bind("<Return>", lambda event: self.moveMovementEdit("description"))
        conceptEditor.bind("<KP_Enter>", lambda event: self.moveMovementEdit("description"))
        conceptEditor.bind("<Tab>", lambda event: self.moveMovementEdit("description"))
        conceptEditor.bind("<Escape>", self.cancelMovementConceptEdit)
        conceptEditor.bind("<FocusOut>", lambda event: self.finishMovementConceptEdit())
        amountEditor = ttk.Entry(table, width=12)
        self.movementAmountEditors[table] = amountEditor
        amountEditor.bind("<Return>", lambda event: self.moveMovementEdit("amount"))
        amountEditor.bind("<KP_Enter>", lambda event: self.moveMovementEdit("amount"))
        amountEditor.bind("<Tab>", lambda event: self.moveMovementEdit("amount"))
        amountEditor.bind("<Escape>", self.cancelMovementAmountEdit)
        amountEditor.bind("<FocusOut>", self.finishMovementAmountEdit)
    self.duplicatesTable.bind(
        "<Double-Button-1>", self.toggleDuplicateAccepted, add="+")
