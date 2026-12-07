import csv
import io
import sqlite3
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from configureToolWindow import configureToolWindow
from createResponsiveToolbar import createResponsiveToolbar
from filterCategoryPopup import bindCategoryPopup
from filterTable import TableFilter
from showConceptRules import conceptWithoutReference, normalizeConcept
from validateCategoryColor import validateCategoryColor
from projectTickets.manageTableEditing import bindPopupReturn, revealTableCell
















from bindClassMixins import bindClassMixins
from buildCategoryMappingTables import BuildCategoryMappingTablesMixin
from editCategoryMappingConflicts import EditCategoryMappingConflictsMixin


class CategoryMappingsView(BuildCategoryMappingTablesMixin, EditCategoryMappingConflictsMixin):
    def __init__(self, parent, connection, onChange, databaseChoices=None):
        frame, controls = self.initializeView(
            parent, connection, onChange, databaseChoices)
        tableFrame, conflictFrame = self.buildMappingNotebook(frame)
        self.buildMappingTable(frame, controls, tableFrame)
        self.buildConflictTable(frame, conflictFrame)
        self.buildMappingActions(frame)
        self.showRows(self.rows, self.conflicts)

    def initializeView(
            self, parent, connection, onChange, databaseChoices):
        self.connection = connection
        self.onChange = onChange
        self.databaseChoices = databaseChoices or [
            ("Active database", connection)]
        self.conflicts = []
        self.mappingChangesPending = False
        self.reducedMappings = tk.BooleanVar(value=False)
        self.rows, self.conflicts = loadAllCategoryMappings(
            self.databaseChoices, self.reducedMappings.get())
        self.window = tk.Toplevel(parent)
        configureToolWindow(
            self.window, "Export concepts vs category", "1000x680")
        self.window.transient(parent)
        self.window.grab_set()
        self.window.protocol("WM_DELETE_WINDOW", self.closeView)
        frame = ttk.Frame(self.window, padding=10)
        frame.pack(fill="both", expand=True)
        controls = createResponsiveToolbar(frame, pady=(0, 6))
        ttk.Button(
            controls, text="Export CSV...",
            command=self.exportFile).pack(side="left")
        ttk.Checkbutton(
            controls, text="Reduced",
            variable=self.reducedMappings,
            command=self.changeMappingMode).pack(
                side="left", padx=(14, 0))
        self.conflictStatus = tk.StringVar()
        ttk.Label(
            controls, textvariable=self.conflictStatus,
            foreground="#b42318").pack(side="left", padx=(12, 0))
        return frame, controls





    def showRows(self, rows, conflicts=None):
        self.rows = rows
        self.conflicts = conflicts or []
        self.tableFilter.clear()
        for index, row in enumerate(rows):
            self.table.insert(
                "", "end", iid=str(index), values=row[:2])
        self.tableFilter.load()
        self.conflictFilter.clear(notify=False)
        for index, (concept, databases) in enumerate(
                groupCategoryConflicts(self.conflicts)):
            values = [concept]
            for database, connection in self.databaseChoices:
                categories = databases.get(database, ())
                values.append(" / ".join(categories))
            self.conflictTable.insert(
                "", "end", iid=str(index), values=values)
        self.conflictFilter.load()
        self.conflictStatus.set(
            f"Conflicts: {len(set(normalizeConcept(row[1]) for row in self.conflicts))}"
            if self.conflicts else "")






    def closeView(self):
        if self.mappingChangesPending:
            self.onChange()
            self.mappingChangesPending = False
        self.window.destroy()


    def loadDatabaseMappings(self):
        self.showRows(*loadAllCategoryMappings(
            self.databaseChoices, self.reducedMappings.get()))

    def changeMappingMode(self):
        self.loadDatabaseMappings()

    def exportFile(self):
        if not self.rows:
            messagebox.showinfo(
                "Export mappings", "There are no mappings to export.",
                parent=self.window)
            return
        path = filedialog.asksaveasfilename(
            parent=self.window, title="Export concept/category mappings",
            defaultextension=".csv",
            initialfile="concept-category-mappings.csv",
            filetypes=(("CSV files", "*.csv"), ("All files", "*.*")))
        if not path: return
        try:
            writeCategoryMappings(path, self.rows)
        except (OSError, ValueError) as error:
            messagebox.showerror(
                "Export failed", str(error), parent=self.window)
            return
        messagebox.showinfo(
            "Mappings exported",
            f"Saved {len(cleanCategoryMappings(self.rows))} mappings "
            f"to {Path(path).name}.",
            parent=self.window)


bindClassMixins(CategoryMappingsView, globals())
from categoryMappingData import (
    loadCategoryMappings,
    cleanCategoryMappings,
    loadAllCategoryMappings,
    groupCategoryConflicts)

from categoryMappingFiles import (
    readCategoryMappingRows,
    readCategoryMappings,
    writeCategoryMappings,
    applyCategoryMappings)

