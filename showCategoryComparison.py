from loadCategoryComparison import LoadCategoryComparisonMixin
from bindClassMixins import bindClassMixins
from renderCategoryComparison import RenderCategoryComparisonMixin
from editCategoryComparison import EditCategoryComparisonMixin
from saveCategoryComparison import SaveCategoryComparisonMixin
import sqlite3
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from configureToolWindow import configureToolWindow
from createResponsiveToolbar import createResponsiveToolbar
from filterTable import TableFilter
from filterCategoryPopup import bindCategoryPopup, bindComboboxFocusOut
from openExistingDatabase import openExistingDatabase
from projectTickets.manageTableEditing import bindPopupReturn, nextEditableCell, revealTableCell


class CategoryComparisonView(LoadCategoryComparisonMixin, RenderCategoryComparisonMixin, EditCategoryComparisonMixin, SaveCategoryComparisonMixin):
    SELECT_DATABASE = "Select database..."

    def __init__(self, parent, connection, onChange, databaseChoices=None):
        frame, controls, childNames = self.initializeComparison(
            parent, connection, onChange, databaseChoices)
        self.buildComparisonTable(frame)
        self.finishComparisonView(frame, controls, childNames)

    def initializeComparison(
            self, parent, connection, onChange, databaseChoices):
        self.window = tk.Toplevel(parent)
        configureToolWindow(self.window, "Compare Database Categories")
        self.connection = connection
        self.onChange = onChange
        self.ownedConnection = None
        self.databaseChoices = {}
        for index, (name, database) in enumerate(databaseChoices or [
                ("Active database", connection)], 1):
            label = name if name not in self.databaseChoices else f"{name} #{index}"
            self.databaseChoices[label] = database
        self.childConnection = None
        self.parentColors = {}
        self.childColors = {}
        self.newParentCategories = set()
        self.newChildCategories = set()
        self.pendingColors = {}
        self.pendingParentColors = {}
        frame = ttk.Frame(self.window, padding=10)
        frame.pack(fill="both", expand=True)
        controls = createResponsiveToolbar(frame)
        ttk.Label(controls, text="Parent database:").pack(side="left")
        self.parentDatabase = tk.StringVar()
        self.parentPicker = ttk.Combobox(
            controls, textvariable=self.parentDatabase,
            values=tuple(self.databaseChoices), state="readonly", width=28)
        self.parentPicker.pack(side="left", padx=(4, 16))
        self.parentPicker.bind(
            "<<ComboboxSelected>>", self.changeParentDatabase)
        ttk.Label(controls, text="Child database:").pack(side="left")
        self.childDatabase = tk.StringVar()
        self.childPicker = ttk.Combobox(
            controls, textvariable=self.childDatabase,
            values=(*self.databaseChoices, self.SELECT_DATABASE),
            state="readonly", width=28)
        self.childPicker.pack(side="left", padx=(4, 0))
        self.childPicker.bind(
            "<<ComboboxSelected>>", self.changeChildDatabase)
        active = next(
            (name for name, database in self.databaseChoices.items()
             if database is connection), next(iter(self.databaseChoices)))
        self.parentDatabase.set(active)
        childNames = [
            name for name, database in self.databaseChoices.items()
            if database is not connection]
        if childNames: self.childDatabase.set(childNames[0])
        self.summary = tk.StringVar(value=" |  Parent: 0  |  Child: 0")
        ttk.Label(controls, textvariable=self.summary).pack(
            side="left", padx=(12, 0))
        return frame, controls, childNames

    def buildComparisonTable(self, frame):
        tableFrame = ttk.Frame(frame)
        tableFrame.pack(fill="both", expand=True, pady=(8, 0))
        self.table = ttk.Treeview(
            tableFrame, columns=(
                "parent", "parentColor", "child", "childColor", "matchColor"),
            show="headings", selectmode="browse")
        for column, title, width in (
                ("parent", "Category Parent", 320),
                ("parentColor", "Parent color", 100),
                ("child", "Category Child", 320),
                ("childColor", "Child color", 100),
                ("matchColor", "Match color", 120)):
            self.table.heading(column, text=title)
            self.table.column(column, width=width)
        vertical = ttk.Scrollbar(
            tableFrame, orient="vertical", command=self.table.yview)
        horizontal = ttk.Scrollbar(
            tableFrame, orient="horizontal", command=self.table.xview)
        self.table.configure(
            yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self.table.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        tableFrame.rowconfigure(0, weight=1)
        tableFrame.columnconfigure(0, weight=1)
        self.tableFilter = TableFilter(frame, self.table)
        self.tableFilter.controls.pack_forget()
        self.tableFilter.showSelectionSummary(frame)
        self.table.bind("<Double-Button-1>", self.editCell)
        self.table.bind("<Configure>", self.positionMatchButtons, add="+")
        self.table.bind("<MouseWheel>", self.positionMatchButtons, add="+")
        self.table.bind("<ButtonRelease-1>", self.positionMatchButtons, add="+")
        self.table.bind("<Map>", self.positionMatchButtons, add="+")
        self.matchButtons = {}
        self.colorSwatches = {}
        self.editor = ttk.Combobox(self.table)
        self.editorValues = ()
        bindCategoryPopup(self.editor, lambda: self.editorValues)
        self.editor.bind("<<ComboboxSelected>>", self.saveEdit)
        self.editor.bind("<Return>", self.moveEdit)
        self.editor.bind("<KP_Enter>", self.moveEdit)
        self.editor.bind("<Tab>", self.moveEdit)
        bindPopupReturn(self.editor, self.moveEdit)
        bindComboboxFocusOut(self.editor, self.saveEdit)
        self.editor.bind("<Escape>", self.cancelEdit)
        self.editSession = None
        self.matchButtonAfter = set()
        self.window.bind(
            "<Destroy>", self.cancelMatchButtonRefresh, add="+")

    def finishComparisonView(self, frame, controls, childNames):
        footer = ttk.Frame(frame)
        footer.pack(fill="x", pady=(8, 0))
        ttk.Button(footer, text="Close", command=self.close).pack(side="right")
        ttk.Button(footer, text="Accept",
                   command=self.accept).pack(
                       side="right", padx=(0, 6))
        if childNames: self.changeChildDatabase()
        for delay in (0, 50, 200):
            self.scheduleMatchButtons(delay)

bindClassMixins(CategoryComparisonView, globals())













