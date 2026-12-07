import csv
import sqlite3
import tkinter as tk
from tkinter import filedialog, messagebox

from manageCategoryMappings import readCategoryMappingRows
from refreshApplication import finishRefreshEditors
from showConceptRules import normalizeConcept
from validateCategoryColor import validateCategoryColor


def readCategoryColors(path):
    rows = readCategoryMappingRows(path)
    if not rows: raise ValueError("The file is empty.")
    header = [normalizeConcept(value) for value in rows[0]]
    if tuple(header) not in (("concept", "category", "color"), ("category", "concept", "color")):
        raise ValueError("The CSV header must contain Concept, Category and Color.")
    categoryIndex, colorIndex = header.index("category"), header.index("color")
    colors = {}
    for number, row in enumerate(rows[1:], 2):
        if not any(value.strip() for value in row): continue
        if len(row) <= colorIndex: raise ValueError(f"Row {number} does not contain a Color column.")
        category = row[categoryIndex].strip()
        color = row[colorIndex].strip()
        if not color: continue
        key = normalizeConcept(category)
        if not key: raise ValueError(f"Row {number} has an empty Category.")
        try:
            color = validateCategoryColor(color)
        except ValueError as error:
            raise ValueError(f"Row {number}: {error}") from None
        if key in colors and colors[key] != color:
            raise ValueError(f'Category "{category}" has conflicting colors in the CSV.')
        colors[key] = color
    return colors


def applyCategoryColors(connection, colors):
    categories = {}
    for name, oldColor in connection.execute("SELECT name, color FROM concepts"):
        key = normalizeConcept(name)
        if key not in colors: continue
        if key in categories: raise ValueError(f'Category "{name}" matches more than one database category.')
        categories[key] = (name, oldColor or "")
    changes = [(colors[key], name) for key, (name, oldColor) in categories.items()
               if oldColor.casefold() != colors[key].casefold()]
    if not changes: return 0
    with connection:
        connection.executemany("UPDATE concepts SET color = ? WHERE name = ?", changes)
    return len(changes)


def importCategoryColorsAction(application):
    try:
        path = filedialog.askopenfilename(
            parent=application.window, title="Import ConceptCategoryColor",
            filetypes=(("CSV files", "*.csv"), ("Table files", "*.tsv *.txt"), ("All files", "*.*")))
    except tk.TclError as error:
        messagebox.showerror("Import colors failed", str(error), parent=application.window)
        return
    if not path: return
    try:
        colors = readCategoryColors(path)
        if not finishRefreshEditors(application): return
        updated = applyCategoryColors(application.connection, colors)
    except (OSError, UnicodeError, csv.Error, ValueError, sqlite3.Error) as error:
        messagebox.showerror("Import colors failed", str(error), parent=application.window)
        return
    if updated: application.refresh()
    messagebox.showinfo("Import colors", f"Updated {updated} category color(s).", parent=application.window)
