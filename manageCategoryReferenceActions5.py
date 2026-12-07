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


class CategoryReferenceViewActions5Mixin:
    def renderReferences(self):
        self.referenceFilter.clear()
        saved = self.savedReferences()
        pending = sorted(
            self.pending.values(),
            key=lambda row: (
                not row["conflict"],
                row["concept"].casefold(),
                (row["source"] or "").casefold(),
                row["category"].casefold()))
        rows = [
            (row["concept"], row["source"] or "",
             row["category"], row["color"],
             row["current"] or "N/A",
             "Already" if row.get("already")
             else "Conflict" if row["conflict"] else "Update",
             "" if row.get("already")
             else "Omit" if row["conflict"] else "Update",
             "" if row.get("already")
             else "referenceConflict"
             if row["conflict"] else "referenceNew",
             self.referenceUsedText(
                 row["concept"], row["source"])
             ) for row in (*pending, *sorted(
                 self.already.values(),
                 key=lambda value: (
                     value["concept"].casefold(),
                     (value["source"] or "").casefold())))
            ]
        pendingKeys = set(self.pending) | set(self.already)
        for index, row in enumerate(rows):
            item = str(index)
            self.referenceTable.insert(
                "", "end", iid=item, values=(
                    row[0], row[1], row[4], row[2], row[3],
                    row[8], row[5], row[6]),
                tags=(row[7],) if row[7] else ())
            self.displayed[item] = row
        self.referenceFilter.load()
        self.status.set(
            formatCountSummary((
                ("Mappings", len(rows)),
                ("Pending", len(self.pending)))))

    def editableDecisionItem(self, item):
        row = self.displayed.get(item)
        return bool(
            row and row[5] in ("Update", "Conflict"))

    def setDecision(self, decision):
        for item in self.referenceTable.selection():
            if not self.editableDecisionItem(item): continue
            self.referenceTable.set(item, "decision", decision)
            self.applyDecisionStyle(item, decision)

    def applyDecisionStyle(self, item, decision):
        row = self.displayed.get(item)
        if row is None: return
        if decision == "Update":
            self.referenceTable.item(
                item, tags=("referenceNew",))
        elif row[5] == "Conflict":
            self.referenceTable.item(
                item, tags=("referenceConflict",))
        else:
            self.referenceTable.item(
                item, tags=())

    def editDecision(self, event):
        if self.referenceTable.identify_region(event.x, event.y) != "cell":
            return
        if self.referenceTable.column(
                self.referenceTable.identify_column(event.x),
                "id") != "decision":
            return
        item = self.referenceTable.identify_row(event.y)
        if not self.editableDecisionItem(item): return
        return self.openDecision(item)

    def openDecision(self, item):
        bounds = self.referenceTable.bbox(item, "decision")
        if not bounds: return
        self.decisionItem = item
        self.decisionEditor.set(
            self.referenceTable.set(item, "decision"))
        x, y, width, height = bounds
        self.decisionEditor.place(
            x=x, y=y, width=width, height=height)
        self.decisionEditor.focus_set()
        self.decisionEditor.tk.call(
            "ttk::combobox::Post", self.decisionEditor)
        return "break"

    def moveDecision(self, event=None):
        item = self.decisionItem
        if item is None: return "break"
        table = self.referenceTable
        rows = table.get_children()
        self.finishDecision()
        target = nextEditableCell(table, item, "decision", ("decision",), rows, item)
        while target and not self.editableDecisionItem(target[0]):
            target = nextEditableCell(table, target[0], "decision", ("decision",), rows, target[0])
        if target and revealTableCell(table, *target): self.openDecision(target[0])
        return "break"

    def finishDecision(self, event=None):
        if self.decisionItem is not None:
            decision = self.decisionEditor.get()
            self.referenceTable.set(
                self.decisionItem, "decision", decision)
            self.applyDecisionStyle(
                self.decisionItem, decision)
        self.decisionEditor.place_forget()
        self.decisionItem = None

    def deleteSavedReferences(self):
        count = sum(
            connection.execute(
                "SELECT COUNT(*) FROM concept_categories "
                "WHERE category != ''").fetchone()[0]
            for _, connection in self.databaseChoices)
        if not count and not self.pending: return
        if not messagebox.askyesno(
                "Clear saved mappings",
                f"Clear all {count} saved category mappings and "
                f"{len(self.pending)} pending rows?",
                parent=self.window):
            return
        try:
            for _, connection in self.databaseChoices:
                with connection:
                    connection.execute(
                        "UPDATE concept_categories SET category = '' "
                        "WHERE category != ''")
        except sqlite3.Error as error:
            messagebox.showerror(
                "Delete references failed", str(error), parent=self.window)
            return
        self.pending.clear()
        self.already.clear()
        self.renderReferences()
        self.onSave()
