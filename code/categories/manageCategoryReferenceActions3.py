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


class CategoryReferenceViewActions3Mixin:
    def loadTableFile(self):
        try:
            path = filedialog.askopenfilename(
                parent=self.window, title="Load ConceptsCategory",
                filetypes=(
                    ("Table files", "*.csv *.tsv *.txt *.xlsx"),
                    ("All files", "*.*")))
        except tk.TclError as error:
            messagebox.showerror(
                "Load file failed", str(error), parent=self.window)
            return
        if not path: return
        self.loadTablePath(path)

    def loadTablePath(self, path):
        try:
            mappings = readCategoryMappings(path)
        except (OSError, UnicodeError, ValueError):
            self.prepareTablePath(path)
            return
        self.loadMappings(mappings)

    def mappingStates(self, current, key, category, color):
        categoryKey = normalizeConcept(category)
        states = []
        for database, _ in self.databaseChoices:
            entries = current.get(key, {}).get(database, ())
            matched = any(
                normalizeConcept(existingCategory) == categoryKey
                and (not color or existingColor == color)
                for existingCategory, existingColor in entries)
            label = " | ".join(
                existingCategory for existingCategory, _ in entries) or "N/A"
            states.append((database, label, matched))
        return states

    def loadMappings(self, mappings):
        try:
            self.savedReferences()
            current = {}
            for database, connection, concept, category, color in (
                    self.referenceEntries):
                current.setdefault(
                    normalizeConcept(concept), {}).setdefault(
                        database, []).append((category, color))
            pendingCount = unchanged = 0
            for concept, category, color in mappings:
                key = normalizeConcept(concept)
                previous = [
                    pendingKey for pendingKey, row in self.pending.items()
                    if pendingKey[0] == key]
                previousAlready = [
                    alreadyKey for alreadyKey in self.already
                    if alreadyKey[0] == key]
                previousCategories = {
                    row["category"] for pendingKey, row
                    in self.pending.items() if pendingKey[0] == key
                    and row.get("imported")}
                states = self.mappingStates(
                    current, key, category, color)
                if all(matched for _, _, matched in states):
                    for pendingKey in previous:
                        self.pending.pop(pendingKey, None)
                    for alreadyKey in previousAlready:
                        self.already.pop(alreadyKey, None)
                    database, currentCategory, _ = states[0]
                    self.already[(key, database)] = {
                        "concept": concept,
                        "source": database,
                        "category": category,
                        "color": color,
                        "current": currentCategory,
                        "conflict": False,
                        "already": True}
                    unchanged += 1
                    continue
                for pendingKey in previous:
                    self.pending.pop(pendingKey, None)
                for alreadyKey in previousAlready:
                    self.already.pop(alreadyKey, None)
                different = [
                    state for state in states if not state[2]]
                matchedStates = [
                    state for state in states if state[2]]
                if len({
                        (normalizeConcept(label), matched)
                        for _, label, matched in states}) == 1:
                    database, currentCategory, _ = states[0]
                    matchedStates = []
                    different = [(database, currentCategory, False)]
                if len(states) > 1 and len(different) < len(states):
                    self.conflictKeys.add(key)
                for database, currentCategory, _ in matchedStates:
                    self.already[(key, database)] = {
                        "concept": concept,
                        "source": database,
                        "category": category,
                        "color": color,
                        "current": currentCategory,
                        "conflict": False,
                        "already": True}
                for source, currentCategory, _ in different:
                    previousLabel = (
                        " | ".join(sorted(
                            previousCategory
                            for previousCategory in previousCategories
                            if normalizeConcept(previousCategory)
                            != normalizeConcept(currentCategory)))
                        if previousCategories else "")
                    self.pending[(key, source or "")] = {
                        "concept": concept,
                        "source": source,
                        "category": category,
                        "color": color,
                        "current": " | ".join(
                            value for value in (
                                currentCategory,
                                f"Pending: {previousLabel}"
                                if previousLabel else "")
                            if value),
                        "conflict": currentCategory != "N/A",
                        "already": False,
                        "imported": True}
                    pendingCount += 1
        except (OSError, UnicodeError, ValueError) as error:
            messagebox.showerror(
                "Load reference failed", str(error), parent=self.window)
            return
        self.renderReferences()
        self.status.set(
            f"Loaded {pendingCount} pending references from the file."
            f" Unchanged: {unchanged}.")
