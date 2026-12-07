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


class CategoryReferenceViewActions4Mixin:
    def acceptPreparedTable(
            self, window, rows, mapping, selections, hasHeaders):
        concept = mapping.get(selections["concept"].get())
        category = mapping.get(selections["category"].get())
        color = mapping.get(selections["color"].get())
        if concept is None or category is None or concept == category:
            messagebox.showerror(
                "Prepare table",
                "Choose different Concept and Category columns.",
                parent=window)
            return
        prepared = []
        try:
            for row in rows[1 if hasHeaders.get() else 0:]:
                conceptValue = (
                    row[concept].strip()
                    if concept < len(row) else "")
                categoryValue = (
                    row[category].strip()
                    if category < len(row) else "")
                colorValue = (
                    row[color].strip()
                    if color is not None and color < len(row) else "")
                if not conceptValue and not categoryValue:
                    continue
                if (not normalizeConcept(conceptValue)
                        or not normalizeConcept(categoryValue)):
                    raise ValueError(
                        "Every row needs Concept and Category.")
                prepared.append((
                    conceptValue, categoryValue,
                    validateCategoryColor(colorValue)))
        except ValueError as error:
            messagebox.showerror(
                "Prepare table", str(error), parent=window)
            return
        window.destroy()
        self.loadMappings(prepared)

    def prepareTablePath(self, path):
        try:
            rows = parsePastedTable(loadTableData(path))
        except (OSError, UnicodeError, ValueError) as error:
            messagebox.showerror(
                "Load file failed", str(error), parent=self.window)
            return
        rows = [row for row in rows if any(str(value).strip()
                for value in row)]
        if not rows:
            messagebox.showerror(
                "Load file failed", "The file has no table rows.",
                parent=self.window)
            return
        width = max(map(len, rows))
        window = tk.Toplevel(self.window)
        configureToolWindow(
            window, "Prepare ConceptsCategory table", "900x520")
        window.transient(self.window)
        window.grab_set()
        frame = ttk.Frame(window, padding=10)
        frame.pack(fill="both", expand=True)
        hasHeaders = tk.BooleanVar(value=True)
        selections = {
            "concept": tk.StringVar(),
            "category": tk.StringVar(),
            "color": tk.StringVar()}
        labels = [
            f"{index + 1}: {str(rows[0][index]).strip()}"
            if index < len(rows[0]) and str(rows[0][index]).strip()
            else f"Column {index + 1}"
            for index in range(width)]
        mapping = dict(zip(labels, range(width)))
        controls = createResponsiveToolbar(frame, pady=(0, 8))
        ttk.Checkbutton(
            controls, text="Table has headers",
            variable=hasHeaders).pack(side="left")
        for name, title in (
                ("concept", "Concept"), ("category", "Category"),
                ("color", "Color (optional)")):
            ttk.Label(
                controls, text=f"{title}:").pack(
                    side="left", padx=(12, 0))
            ttk.Combobox(
                controls, textvariable=selections[name],
                values=("" if name == "color" else "", *labels),
                state="readonly", width=22).pack(
                    side="left", padx=(4, 0))
        for name, index in (
                ("concept", next((
                    index for index, value in enumerate(rows[0])
                    if normalizeConcept(value) in (
                        "concept", "description", "concepto")), 0)),
                ("category", next((
                    index for index, value in enumerate(rows[0])
                    if normalizeConcept(value) in (
                        "category", "categoria")), min(1, width - 1))),
                ("color", next((
                    index for index, value in enumerate(rows[0])
                    if normalizeConcept(value) == "color"), -1))):
            selections[name].set(
                labels[index] if index >= 0 else "")
        columns = tuple(str(index) for index in range(width))
        table = ttk.Treeview(
            frame, columns=columns, show="headings")
        for index, column in enumerate(columns):
            table.heading(column, text=labels[index])
            table.column(column, width=180)
        for index, row in enumerate(rows[:100]):
            table.insert("", "end", iid=str(index), values=(
                *(row[index] if index < len(row) else ""
                  for index in range(width)),))
        table.pack(fill="both", expand=True)
        ttk.Button(
            frame, text="Accept",
            command=lambda: self.acceptPreparedTable(
                window, rows, mapping, selections, hasHeaders)).pack(
                side="right", pady=(8, 0))
