import sqlite3
import tkinter as tk
from datetime import date, timedelta
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from compareBank import ambiguousBankChanges, applyBankChanges, compareBank, compareSnapshot, comparisonTotals, projectBankChanges
from configureToolWindow import configureToolWindow
from createResponsiveToolbar import createResponsiveToolbar
from filterTable import TableFilter, sizeColumnsToContents, stripeRows
from formatAmount import formatAmount
from getMovements import getMovements
from openExistingDatabase import openExistingDatabase
from openDatabase import openDatabase
from parseBankDate import parseBankDate
from parseMovement import findZeroType, parseMovement
from saveMovement import movementLabels
from showGeneric import GenericView


class BankComparisonViewActions1Mixin:
    def __init__(self, parent, getConnection, onImport, dateDescending=False,
                 databaseChoices=None):
        super().__init__(parent, getConnection, onImport, "Compare Database", withTabs=True, dateDescending=dateDescending)
        configureToolWindow(self.window, "Compare Database", "1000x700")
        self.initializeComparisonState(getConnection, databaseChoices)
        review = self.buildReviewFrame()
        databaseControls = self.buildDatabaseControls(review)
        self.buildComparisonTotals(review, databaseControls)
        tableFrame = self.buildDifferencesTable(review)
        self.finishComparisonView(review, tableFrame)

    def initializeComparisonState(self, getConnection, databaseChoices):
        self.activeConnection = getConnection()
        self.selectedConnection = self.activeConnection
        self.ownedConnection = False
        self.getConnection = lambda: self.selectedConnection
        self.databaseChoices = {}
        for index, (name, connection) in enumerate(databaseChoices or [
                ("Active database", self.activeConnection)], 1):
            label = name if name not in self.databaseChoices else f"{name} #{index}"
            self.databaseChoices[label] = connection
        self.temporaryConnection = None
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.importButton.configure(text="Compare", command=self.compare)
        self.excludeLastDay = tk.BooleanVar(value=True)
        ttk.Checkbutton(self.importButton.master, text="Exclude last day", variable=self.excludeLastDay).pack(side="left", padx=(8, 0))
        self.tableFilter.showSelectionSummary()

    def buildReviewFrame(self):
        review = ttk.Frame(self.notebook, padding=8)
        self.reviewFrame = review
        self.notebook.add(review, text="Differences")
        self.notebook.hide(self.frame)
        return review

    def buildDatabaseControls(self, review):
        databaseControls = createResponsiveToolbar(review, pady=(0, 8))
        ttk.Label(databaseControls, text="Parent database:").pack(side="left")
        self.parentDatabase = tk.StringVar()
        parentPicker = ttk.Combobox(
            databaseControls, textvariable=self.parentDatabase,
            values=tuple(self.databaseChoices), state="readonly", width=28)
        parentPicker.pack(side="left", padx=(4, 16))
        parentPicker.bind("<<ComboboxSelected>>", self.changeParentDatabase)
        ttk.Label(databaseControls, text="Child database:").pack(
            side="left", padx=(0, 4))
        self.childDatabase = tk.StringVar()
        self.childPicker = ttk.Combobox(
            databaseControls, textvariable=self.childDatabase,
            values=(*self.databaseChoices, self.IMPORT_CLIPBOARD,
                    self.SELECT_DATABASE),
            state="readonly", width=28)
        self.childPicker.pack(side="left")
        self.childPicker.bind("<<ComboboxSelected>>", self.changeChildDatabase)
        active = next(
            (name for name, connection in self.databaseChoices.items()
             if connection is self.activeConnection),
            next(iter(self.databaseChoices)))
        self.parentDatabase.set(active)
        childNames = [name for name, connection in self.databaseChoices.items()
                      if connection is not self.activeConnection]
        if childNames: self.childDatabase.set(childNames[0])
        self.comparisonSummary = tk.StringVar()
        self.comparisonScope = tk.StringVar()
        self.cardRefunds = tk.BooleanVar(value=True)
        self.refundLabel = tk.StringVar()
        refundOptions = ttk.Frame(databaseControls)
        refundOptions.pack(side="left", padx=(16, 0))
        self.refundOption = ttk.Checkbutton(refundOptions, text="Card refunds (estimated)", variable=self.cardRefunds, command=self.updateComparisonTotals)
        self.refundOption.pack(side="left")
        self.incomeOption = self.refundOption
        return databaseControls

    def buildComparisonTotals(self, review, databaseControls):
        totals = ttk.Frame(review)
        totals.pack(anchor="w", pady=(4, 6))
        for column, title in enumerate(("Child", "Parent", "Difference", "Difference Applied"), 1):
            ttk.Label(totals, text=title).grid(row=0, column=column, padx=(16, 0), sticky="e")
        self.comparisonValues = {}
        for row, name in enumerate(("Income", "Expenses", "Balance"), 1):
            ttk.Label(totals, text=name).grid(row=row, column=0, sticky="w")
            for column, source in enumerate(("bank", "database", "difference", "applied"), 1):
                variable = tk.StringVar(value="—")
                self.comparisonValues[(name, source)] = variable
                ttk.Label(totals, textvariable=variable).grid(row=row, column=column, padx=(16, 0), sticky="e")

    def buildDifferencesTable(self, review):
        tableFrame = ttk.Frame(review)
        self.differencesTable = ttk.Treeview(tableFrame, columns=("action", "planned", "reference", "match", "date", "type", "description", "account", "amount"), show="headings", selectmode="extended")
        stripeRows(self.differencesTable)
        self.differencesTable.tag_configure("Add", background="#ddf3dd")
        self.differencesTable.tag_configure("Delete", background="#fbe1e1")
        self.differencesFilter = TableFilter(review, self.differencesTable)
        self.differencesFilter.controls.pack_forget()
        self.differencesFilter.showSelectionSummary()
        self.differencesFilter.autoFitToWindow = True
        self.differencesFilter.dateColumn = lambda: "date"
        for column, title, width in (
            ("action", "Action", 80), ("planned", "Apply", 80), ("reference", "Source", 100), ("match", "Match", 130),
            ("date", "Date", 100), ("type", "Type", 80), ("description", "Description", 240),
            ("account", "Account", 140), ("amount", "Amount", 100),
        ):
            self.differencesTable.heading(column, text=title)
            self.differencesTable.column(column, width=width, minwidth=60)
        self.differencesTable.configure(
            displaycolumns=("action", "planned", "reference", "match", "date", "type",
                            "description", "amount"))
        vertical = ttk.Scrollbar(tableFrame, orient="vertical", command=self.differencesTable.yview)
        horizontal = ttk.Scrollbar(tableFrame, orient="horizontal", command=self.differencesTable.xview)
        self.differencesTable.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self.differencesTable.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        tableFrame.columnconfigure(0, weight=1)
        tableFrame.rowconfigure(0, weight=1)
        return tableFrame

    def finishComparisonView(self, review, tableFrame):
        self.planSummary = tk.StringVar(value=" |  To add: 0  |  To delete: 0")
        actionBar = createResponsiveToolbar(review)
        self.actionBar = actionBar
        ttk.Button(actionBar, text="Select all", command=lambda: self.differencesTable.selection_set(self.differencesTable.get_children())).pack(side="left")
        ttk.Button(actionBar, text="Apply Yes", command=lambda: self.setApply(True)).pack(side="left", padx=(6, 0))
        ttk.Button(actionBar, text="Apply No", command=lambda: self.setApply(False)).pack(side="left", padx=(6, 0))
        ttk.Button(actionBar, text="Set Add", command=lambda: self.setAction("Add")).pack(side="left", padx=(6, 0))
        ttk.Button(actionBar, text="Set Delete", command=lambda: self.setAction("Delete")).pack(side="left", padx=(6, 0))
        self.differencesFilter.showCompactSummary(actionBar)
        ttk.Label(actionBar, textvariable=self.planSummary).pack(
            side="left", padx=(12, 0))
        footer = ttk.Frame(review)
        footer.pack(side="bottom", fill="x")
        ttk.Button(footer, text="Accept changes...",
                   command=self.acceptChanges).pack(side="right")
        tableFrame.pack(fill="both", expand=True)
        self.review = None
        self.bankRows = []
        self.differences = []
        self.actions = []
        self.planned = set()
        self.updatePlan()
        self.notebook.select(self.reviewFrame)
        if self.childDatabase.get(): self.changeChildDatabase()

    def changeParentDatabase(self, event=None):
        self.selectedConnection = self.databaseChoices[self.parentDatabase.get()]
        self.getConnection = lambda: self.selectedConnection
        if self.childDatabase.get(): self.changeChildDatabase()
