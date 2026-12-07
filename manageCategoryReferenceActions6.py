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


class CategoryReferenceViewActions6Mixin:
    def cleanReferences(self):
        if not self.pending and not any(
                connection.execute(
                    "SELECT 1 FROM concept_categories "
                    "WHERE category != '' LIMIT 1").fetchone()
                for _, connection in self.databaseChoices):
            return
        if not messagebox.askyesno(
                "Clear mappings",
                "Clear the saved category mappings and pending import "
                "so a new ConceptsCategory file can be loaded?",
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
                "Clean references failed", str(error),
                parent=self.window)
            return
        self.pending.clear()
        self.already.clear()
        self.renderReferences()
        self.onSave()
        self.loadTableFile()

    def saveReference(self):
        accepted = []
        handled = []
        for item in self.referenceTable.get_children():
            row = self.displayed.get(item)
            if not row or row[5] not in (
                    "Update", "Conflict"): continue
            decision = self.referenceTable.set(item, "decision")
            if decision == "Update":
                accepted.append((
                    row[0], row[2], row[3], row[1]))
            if decision in ("Update", "Omit"):
                handled.append((
                    normalizeConcept(row[0]), row[1]))
        if not handled and not self.unified:
            messagebox.showinfo(
                "Accept references",
                "Select Update or Omit for at least one pending row.",
                parent=self.window)
            return
        unifiedMappings = []
        if self.unified:
            unified = {}
            for database, _, concept, category, color in (
                    self.referenceEntries):
                unified.setdefault(
                    normalizeConcept(concept), {}).setdefault(
                        normalizeConcept(category), (
                            concept, category, color))
            unifiedMappings = [
                next(iter(categories.values()))
                for categories in unified.values()
                if len(categories) == 1]
            for concept, category, color, _ in accepted:
                key = normalizeConcept(concept)
                unifiedMappings = [
                    mapping for mapping in unifiedMappings
                    if normalizeConcept(mapping[0]) != key]
                unifiedMappings.append((concept, category, color))
        changedColors = 0
        try:
            for database, connection in self.databaseChoices:
                existingColors = dict(connection.execute(
                    "SELECT name, color FROM concepts"))
                databaseColorsChanged = 0
                with connection:
                    mappings = (
                        unifiedMappings if self.unified else [
                            (concept, category, color)
                            for concept, category, color, source
                            in accepted
                            if not source or source == database])
                    for concept, category, color in mappings:
                        key = normalizeConcept(concept)
                        obsolete = [
                            row for row in connection.execute(
                                "SELECT description FROM concept_categories")
                            if normalizeConcept(row[0]) == key]
                        connection.executemany(
                            "UPDATE concept_categories SET category = '' "
                            "WHERE description = ?",
                            obsolete)
                        connection.execute(
                            "INSERT INTO concept_categories "
                            "(description, category) VALUES (?, ?) "
                            "ON CONFLICT(description) DO UPDATE "
                            "SET category = excluded.category",
                            (concept, category))
                        if color and existingColors.get(
                                category, "") != color:
                            databaseColorsChanged += 1
                        connection.execute(
                            "INSERT INTO concepts (name, color) VALUES (?, ?) "
                            "ON CONFLICT(name) DO UPDATE SET color = "
                            "CASE WHEN excluded.color != '' "
                            "THEN excluded.color ELSE concepts.color END",
                            (category, color))
                    changedColors += databaseColorsChanged
        except sqlite3.Error as error:
            messagebox.showerror(
                "Reference failed", str(error), parent=self.window)
            return
        for pendingKey in handled:
            self.pending.pop(pendingKey, None)
        self.renderReferences()
        self.onSave()
        self.status.set(
            f"Saved {len(unifiedMappings) if self.unified else len(accepted)} references. "
            f"Colors changed: {changedColors}.")
        self.window.destroy()
