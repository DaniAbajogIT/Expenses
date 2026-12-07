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


class CategoryReferenceViewActions2Mixin:
    def savedReferences(self):
        self.referenceEntries = []
        self.referenceUsage = {}
        for database, connection in self.databaseChoices:
            colors = dict(connection.execute(
                "SELECT name, color FROM concepts"))
            usage = []
            for concept, in connection.execute(
                    "SELECT COALESCE(mc.concept, m.description) "
                    "FROM movements m LEFT JOIN movement_concepts mc "
                    "ON mc.movementId = m.id"):
                for text in {
                        normalizeConcept(concept),
                        normalizeConcept(
                            conceptWithoutReference(concept))}:
                    words = text.split()
                    usage.extend(
                        " ".join(words[start:end])
                        for start in range(len(words))
                        for end in range(start + 1, len(words) + 1))
            self.referenceUsage[database] = set(usage)
            for category, concept in connection.execute(
                    "SELECT category, description FROM concept_categories "
                    "WHERE category != ''"):
                self.referenceEntries.append((
                    database, connection, concept, category,
                    colors.get(category, "")))
        grouped = {}
        current = {}
        for database, _, concept, category, color in self.referenceEntries:
            key = (
                normalizeConcept(concept), normalizeConcept(category))
            value = grouped.get(key)
            if value is None or not value[2] and color:
                grouped[key] = (concept, category, color)
            current.setdefault(normalizeConcept(concept), []).append(
                (database, category))
        self.savedReferenceCurrent = {}
        for concept, values in current.items():
            categories = {
                normalizeConcept(category): category
                for _, category in values}
            if len(categories) == 1:
                self.savedReferenceCurrent[concept] = next(
                    iter(categories.values()))
                continue
            self.savedReferenceCurrent[concept] = " | ".join(
                f"{database}: {category}"
                for database, category in values)
        return sorted(
            grouped.values(),
            key=lambda row: (
                normalizeConcept(row[0]),
                normalizeConcept(row[1])))

    def referenceUsedText(self, concept, source=None):
        key = normalizeConcept(concept)
        if source == "All SQL":
            return "Yes" if any(
                key in self.referenceUsage.get(database, set())
                for database, _ in self.databaseChoices) else "No"
        values = [
            (database, key in self.referenceUsage.get(database, set()))
            for database, _ in self.databaseChoices
            if source is None or database == source]
        if len(values) == 1: return "Yes" if values[0][1] else "No"
        return " | ".join(
            f"{database}: {'Yes' if used else 'No'}"
            for database, used in values)

    def loadReferenceConflicts(self):
        self.savedReferences()
        references = {}
        for database, _, concept, category, color in self.referenceEntries:
            references.setdefault(
                normalizeConcept(concept), []).append(
                    (database, concept, category, color))
        for key, values in references.items():
            categories = {
                normalizeConcept(category)
                for _, _, category, _ in values}
            databases = {database for database, _, _, _ in values}
            if len(categories) < 2:
                if databases == {
                        database for database, _ in self.databaseChoices}:
                    database, concept, category, color = values[0]
                    self.already[(key, "All SQL")] = {
                        "concept": concept,
                        "source": "All SQL",
                        "category": category,
                        "color": color,
                        "current": category,
                        "conflict": False,
                        "already": True,
                        "imported": False}
                else:
                    database, concept, category, color = values[0]
                    self.already[(key, database)] = {
                        "concept": concept,
                        "source": database,
                        "category": category,
                        "color": color,
                        "current": category,
                        "conflict": False,
                        "already": True,
                        "imported": False}
                continue
            self.conflictKeys.add(key)
            preferredDatabase = self.databaseChoices[0][0]
            preferred = next(
                ((concept, category, color)
                 for database, concept, category, color in values
                 if database == preferredDatabase), values[0][1:])
            concept, category, color = preferred
            entries = {}
            for database, sourceConcept, current, currentColor in values:
                entries.setdefault(database, []).append((
                    current, currentColor))
            for database, _ in self.databaseChoices:
                sourceEntries = entries.get(database, ())
                current = (
                    " | ".join(
                        value for value, _ in sourceEntries) or "N/A")
                matches = any(
                    normalizeConcept(value)
                    == normalizeConcept(category)
                    for value, _ in sourceEntries)
                target = (
                    self.already if matches else self.pending)
                target[(key, database)] = {
                    "concept": concept,
                    "source": database,
                    "category": category,
                    "color": color,
                    "current": current,
                    "conflict": not matches,
                    "already": matches,
                    "imported": False}
