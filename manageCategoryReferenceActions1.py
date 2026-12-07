import sqlite3
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from configureToolWindow import configureToolWindow
from createResponsiveToolbar import createResponsiveToolbar
from filterTable import TableFilter
from filterCategoryPopup import bindComboboxFocusOut
from formatCountSummary import formatCountSummary
from loadTableFileData import loadTableData
from manageCategoryMappings import readCategoryMappings
from parsePastedTable import parsePastedTable
from showConceptRules import conceptWithoutReference, normalizeConcept
from validateCategoryColor import validateCategoryColor
from projectTickets.manageTableEditing import bindPopupReturn, nextEditableCell, revealTableCell


class CategoryReferenceViewActions1Mixin:
    def __init__(
            self, parent, connection, onSave,
            databaseChoices=None, showSaved=True, unified=False):
        self.window = tk.Toplevel(parent)
        configureToolWindow(
            self.window, "Edit Concepts Category table", "1000x650")
        self.window.transient(parent)
        self.window.grab_set()
        self.connection = connection
        self.onSave = onSave
        self.databaseChoices = databaseChoices or [
            ("Active database", connection)]
        self.showSaved = showSaved
        self.unified = unified
        self.conflictKeys = set()
        self.pending = {}
        self.already = {}
        self.displayed = {}
        self.frame = ttk.Frame(self.window, padding=10)
        self.frame.pack(fill="both", expand=True)
        controls = createResponsiveToolbar(self.frame, pady=(0, 8))
        ttk.Button(
            controls, text="Load file...",
            command=self.loadTableFile).pack(side="left")
        ttk.Button(
            controls, text="Set update",
            command=lambda: self.setDecision("Update")).pack(
                side="left", padx=(8, 0))
        ttk.Button(
            controls, text="Set omit",
            command=lambda: self.setDecision("Omit")).pack(
                side="left", padx=(8, 0))
        ttk.Button(
            controls, text="Clear mappings",
            command=self.cleanReferences).pack(side="left", padx=(8, 0))
        self.status = tk.StringVar()
        self.referenceTable = ttk.Treeview(
            self.frame,
            columns=(
                "concept", "source", "currentCategory", "newCategory",
                "color", "used", "status", "decision"),
            show="headings", selectmode="extended")
        for column, title, width in (
                ("concept", "Concept", 360),
                ("source", "Source", 120),
                ("currentCategory", "Category current", 180),
                ("newCategory", "Category new", 180),
                ("color", "Color", 100),
                ("used", "Used", 80),
                ("status", "Status", 120),
                ("decision", "Decision", 100)):
            self.referenceTable.heading(column, text=title)
            self.referenceTable.column(
                column, width=width, anchor="center"
                if column in ("color", "status", "decision") else "w")
        vertical = ttk.Scrollbar(
            self.frame, orient="vertical", command=self.referenceTable.yview)
        horizontal = ttk.Scrollbar(
            self.frame, orient="horizontal",
            command=self.referenceTable.xview)
        self.referenceTable.configure(
            yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self.referenceTable.pack(fill="both", expand=True)
        vertical.place(in_=self.referenceTable, relx=1, rely=0, y=-1,
                       anchor="ne", relheight=1)
        horizontal.pack(fill="x")
        self.referenceTable.tag_configure(
            "referenceNew", background="#e1f3df", foreground="#205b16")
        self.referenceTable.tag_configure(
            "referenceConflict", background="#f8dddd", foreground="#8a1717")
        self.referenceTable.tag_configure(
            "referenceAlready", background="#eeeeee", foreground="#666666")
        self.referenceFilter = TableFilter(controls, self.referenceTable)
        self.referenceFilter.controls.pack_forget()
        self.referenceFilter.showCompactSummary(controls, "Mappings")
        self.referenceFilter.amountColumn = lambda: None
        self.decisionEditor = ttk.Combobox(
            self.referenceTable, state="readonly",
            values=("Update", "Omit"), width=9)
        self.decisionItem = None
        self.referenceTable.bind(
            "<Double-Button-1>", self.editDecision, add="+")
        self.decisionEditor.bind(
            "<<ComboboxSelected>>", self.finishDecision)
        bindComboboxFocusOut(self.decisionEditor, self.finishDecision)
        self.decisionEditor.bind("<Return>", self.moveDecision)
        self.decisionEditor.bind("<KP_Enter>", self.moveDecision)
        self.decisionEditor.bind("<Tab>", self.moveDecision)
        bindPopupReturn(self.decisionEditor, self.moveDecision)
        ttk.Label(
            self.frame, textvariable=self.status).pack(
                anchor="w", pady=(6, 0))
        footer = ttk.Frame(self.frame)
        footer.pack(fill="x", pady=(6, 0))
        ttk.Button(
            footer,
            text="Accept unified" if self.unified else "Accept changes",
            command=self.saveReference).pack(side="right")
        if self.showSaved: self.loadReferenceConflicts()
        self.renderReferences()
