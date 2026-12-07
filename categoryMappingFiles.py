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
from categoryMappingData import cleanCategoryMappings


def readCategoryMappingRows(path):
    text = Path(path).read_text(encoding="utf-8-sig")
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    return list(csv.reader(io.StringIO(text), dialect))


def readCategoryMappings(path):
    rows = readCategoryMappingRows(path)
    if not rows: raise ValueError("The file is empty.")
    header = [normalizeConcept(value) for value in rows[0]]
    expected = ("concept", "category")
    withColor = tuple(header) in (
        ("concept", "category", "color"),
        ("category", "concept", "color"))
    if tuple(header) not in (
            expected, tuple(reversed(expected)),
            ("concept", "category", "color"),
            ("category", "concept", "color")):
        raise ValueError(
            "The CSV header must contain Concept, Category and optional Color.")
    conceptIndex, categoryIndex = header.index("concept"), header.index("category")
    colorIndex = header.index("color") if withColor else None
    mappings = set()
    for number, row in enumerate(rows[1:], 2):
        if len(row) <= max(conceptIndex, categoryIndex):
            raise ValueError(f"Row {number} does not contain both columns.")
        concept = row[conceptIndex].strip()
        category = row[categoryIndex].strip()
        if not concept and not category: continue
        if not normalizeConcept(concept) or not normalizeConcept(category):
            raise ValueError(f"Row {number} has an empty Concept or Category.")
        color = (
            row[colorIndex].strip()
            if colorIndex is not None and colorIndex < len(row) else "")
        try:
            color = validateCategoryColor(color)
        except ValueError as error:
            raise ValueError(f"Row {number}: {error}") from None
        mappings.add((concept, category, color))
    if not mappings: raise ValueError("The file contains no mappings.")
    return cleanCategoryMappings(mappings)


def writeCategoryMappings(path, mappings):
    mappings = cleanCategoryMappings(mappings)
    with Path(path).open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(("Concept", "Category", "Color"))
        writer.writerows(mappings)


def applyCategoryMappings(connection, mappings):
    replaced = 0
    byReduced = {
        normalizeConcept(mapping[0]): (
            mapping[1],
            validateCategoryColor(
                mapping[2] if len(mapping) > 2 else ""))
        for mapping in cleanCategoryMappings(mappings)}
    currentConcepts = connection.execute(
        "SELECT COALESCE(mc.concept, m.description) "
        "FROM movements m "
        "LEFT JOIN movement_concepts mc ON mc.movementId = m.id "
        "GROUP BY COALESCE(mc.concept, m.description)").fetchall()
    currentMappings = list(mappings)
    for (currentConcept,) in currentConcepts:
        reduced = normalizeConcept(conceptWithoutReference(currentConcept))
        if reduced in byReduced:
            category, color = byReduced[reduced]
            currentMappings.append((currentConcept, category, color))
    assignments = {}
    for mapping in currentMappings:
        concept, category = mapping[:2]
        color = validateCategoryColor(
            mapping[2] if len(mapping) > 2 else "")
        category = " ".join(str(category).split())
        current = assignments.get(concept)
        if (current is not None
                and normalizeConcept(current[0])
                != normalizeConcept(category)):
            raise ValueError(
                f'The concept "{concept}" has conflicting categories.')
        assignments[concept] = (
            category, color or (current[1] if current else ""))
    with connection:
        for concept, (category, color) in assignments.items():
            connection.execute(
                "INSERT INTO concepts (name, color) VALUES (?, ?) "
                "ON CONFLICT(name) DO UPDATE SET color = "
                "CASE WHEN excluded.color != '' "
                "THEN excluded.color ELSE concepts.color END",
                (category, color))
            current = connection.execute(
                "SELECT category FROM concept_categories "
                "WHERE description = ?", (concept,)).fetchone()
            if current is not None and current[0] and current[0] != category:
                replaced += 1
            connection.execute(
                "INSERT INTO concept_categories "
                "(description, category) VALUES (?, ?) "
                "ON CONFLICT(description) DO UPDATE "
                "SET category = excluded.category",
                (concept, category))
    return replaced
