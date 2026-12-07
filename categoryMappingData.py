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


def loadCategoryMappings(connection, reduced=False):
    rows = connection.execute(
        "SELECT cc.description, cc.category, "
        "COALESCE(c.color, '') "
        "FROM concept_categories cc "
        "LEFT JOIN concepts c ON c.name = cc.category "
        "WHERE cc.category != '' "
        "GROUP BY cc.description, cc.category "
        "ORDER BY lower(cc.description), lower(cc.category)"
    ).fetchall()
    mappings = [
        (conceptWithoutReference(concept) if reduced else concept,
         category, color)
        for concept, category, color in rows]
    unique = {}
    for concept, category, color in mappings:
        unique.setdefault(
            (normalizeConcept(concept), normalizeConcept(category)),
            (concept, category, color))
    return sorted(
        unique.values(),
        key=lambda row: (
            normalizeConcept(row[0]), normalizeConcept(row[1])))


def cleanCategoryMappings(mappings):
    cleaned = {}
    for mapping in mappings:
        concept, category = mapping[:2]
        color = validateCategoryColor(
            mapping[2] if len(mapping) > 2 else "")
        concept = " ".join(str(concept).split())
        category = " ".join(str(category).split())
        if not concept and not category: continue
        if not normalizeConcept(concept) or not normalizeConcept(category):
            raise ValueError("Every mapping must contain a Concept and Category.")
        key = normalizeConcept(concept)
        categoryKey = normalizeConcept(category)
        current = cleaned.get(key)
        if current is None:
            cleaned[key] = (concept, category, categoryKey, color)
            continue
        if current[2] != categoryKey:
            raise ValueError(
                f'The concept "{concept}" has conflicting categories: '
                f'"{current[1]}" and "{category}".')
        if not current[3] and color:
            cleaned[key] = (current[0], current[1], current[2], color)
    return sorted(
        ((concept, category, color)
         for concept, category, _, color in cleaned.values()),
        key=lambda row: (normalizeConcept(row[0]), row[1].casefold(), row[1]))


def loadAllCategoryMappings(databaseChoices, reduced=False):
    records = []
    for database, connection in databaseChoices:
        for concept, category, color in loadCategoryMappings(
                connection, reduced):
            records.append((
                database, " ".join(str(concept).split()),
                " ".join(str(category).split()), color))
    groups = {}
    for database, concept, category, color in records:
        if not normalizeConcept(concept) or not normalizeConcept(category):
            continue
        groups.setdefault(normalizeConcept(concept), []).append(
            (database, concept, category, color))
    mappings = []
    conflicts = []
    for key in sorted(groups):
        rows = groups[key]
        categories = {
            normalizeConcept(category): (
                category, database, concept, color)
            for database, concept, category, color in rows
        }
        if len(categories) == 1:
            _, database, concept, color = next(iter(
                categories.values()))
            category = next(iter(categories))
            category = next(
                value[2] for value in rows
                if normalizeConcept(value[2]) == category)
            mappings.append((concept, category, color))
        else:
            conflicts.extend(sorted(
                ((database, concept, category)
                 for database, concept, category, _ in rows),
                key=lambda row: (
                    row[0].casefold(), row[1].casefold(),
                    row[2].casefold())))
            first = rows[0]
            mappings.append((first[1], first[2], first[3]))
    return mappings, conflicts


def groupCategoryConflicts(conflicts):
    grouped = {}
    for database, concept, category in conflicts:
        group = grouped.setdefault(
            normalizeConcept(concept), (concept, {}))
        group[1].setdefault(database, set()).add(category)
    return [
        (concept, {
            database: sorted(categories, key=lambda value: value.casefold())
            for database, categories in databases.items()})
        for concept, databases in (
            grouped[key] for key in sorted(grouped))
    ]
