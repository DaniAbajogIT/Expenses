import re
import sqlite3
import tkinter as tk
import unicodedata
from functools import lru_cache
from tkinter import messagebox, ttk

from configureToolWindow import configureToolWindow, scheduleToolWindowPlacement
from createResponsiveToolbar import createResponsiveToolbar
from filterTable import TableFilter
from filterCategoryPopup import bindCategoryPopup


@lru_cache(maxsize=8192)
def normalizeConcept(text):
    normalized = unicodedata.normalize("NFKD", text.casefold())
    return " ".join("".join(character if character.isalnum() else " " for character in normalized if not unicodedata.combining(character)).split())


def cleanConceptMetadata(text):
    value = text.strip()
    while value.endswith(")"):
        positions = (
            value.rfind(" (Original:"),
            value.rfind(" (Split:"),
            value.rfind(" (split remainder)"),
        )
        position = max(positions)
        if position < 0: break
        value = value[:position].rstrip()
    return value


def matchesConcept(pattern, normalized):
    return bool(pattern and (pattern in normalized or (pattern == "amazon" and "amazo" in normalized.split())))


@lru_cache(maxsize=8192)
def conceptWithoutReference(description):
    leading = re.match(
        r"^\s*(?:n(?:[º°o.]*)?[\s:#-]*)?[0-9]{3,}"
        r"(?:[\s/#:-]*[0-9]+)*"
        r"(?:[\s/#:-]+|(?=[^\d\s/#:-]))",
        description, re.IGNORECASE)
    if leading:
        candidate = description[leading.end():].strip()
        if any(len(word) >= 4 and word.isalpha() for word in normalizeConcept(candidate).split()):
            description = candidate
    match = re.search(
        r"(?:\s+|[*#]\s*)(?:(?:id|ref|referencia)[\s:#-]*(?=[a-z0-9]*[0-9])[a-z0-9]+|"
        r"(?:n(?:[º°o.]?|um(?:ero)?)|no\.)[\s:#-]*[0-9]+|"
        r"(?=[a-z0-9]{5,}\s*$)(?=[a-z0-9]*[a-z])(?=[a-z0-9]*[0-9])[a-z0-9]+)\s*$",
        description, re.IGNORECASE,
    )
    if not match: return description.strip()
    base = description[:match.start()].rstrip(" *#:-")
    if not any(len(word) >= 4 and word.isalpha() for word in normalizeConcept(base).split()):
        return description.strip()
    return base


def groupConcepts(descriptions, rules, reduced, automaticPatterns=None):
    groups = {}
    if not reduced:
        for description in descriptions: groups.setdefault(description, []).append(description)
        return groups
    descriptions = list(descriptions)
    patterns = [(normalizeConcept(pattern), replacement) for _, pattern, replacement in rules]
    unmatched = {}
    reserved = set()
    allDescriptions = set(descriptions)
    automaticPatterns = automaticPatterns or {}
    manual = {}
    for description in descriptions:
        normalized = normalizeConcept(description)
        matches = {replacement for pattern, replacement in patterns if matchesConcept(pattern, normalized)}
        if matches:
            name = next(iter(matches)) if len(matches) == 1 else description
            groups.setdefault(name, []).append(description)
            reserved.add(name)
            manual[description] = True
    for description in descriptions:
        if description in manual: continue
        normalized = normalizeConcept(description)
        words = normalized.split()
        name = automaticPatterns.get(words[0]) if words else None
        if name and name not in reserved:
            groups.setdefault(name, []).append(description)
            continue
        base = conceptWithoutReference(description)
        key = normalizeConcept(base)
        unmatched.setdefault(key, []).append((description, base))
    for entries in unmatched.values():
        names = {description for description, _ in entries}
        name = min((base for _, base in entries), key=lambda value: (len(value), value.casefold(), value))
        wasReduced = any(base != description for description, base in entries)
        if (not wasReduced and len(names) < 2) or not normalizeConcept(name) or name in reserved or (name in allDescriptions and name not in names):
            for description, _ in entries: groups.setdefault(description, []).append(description)
        else:
            groups[name] = [description for description, _ in entries]
    return groups

from manageConceptRuleEditing import ConceptRulesViewManageconceptruleediting

class ConceptRulesView(ConceptRulesViewManageconceptruleediting):
    def __init__(self, parent, getConnection, onChange):
        self.window = tk.Toplevel(parent)
        configureToolWindow(self.window, "Reduce concepts")
        self.connection = getConnection()
        self.getConnection = getConnection
        self.onChange = onChange
        frame = ttk.Frame(self.window, padding=10)
        frame.pack(fill="both", expand=True)
        fields = createResponsiveToolbar(frame)
        self.pattern = tk.StringVar()
        self.replacement = tk.StringVar()
        self.category = tk.StringVar()
        ttk.Label(fields, text="Contains:").pack(side="left")
        ttk.Entry(fields, textvariable=self.pattern, width=16).pack(side="left", padx=4)
        ttk.Label(fields, text="Reduced concept:").pack(side="left")
        ttk.Entry(fields, textvariable=self.replacement, width=16).pack(side="left", padx=4)
        ttk.Label(fields, text="Category:").pack(side="left")
        self.categoryEntry = ttk.Combobox(fields, textvariable=self.category, width=16)
        bindCategoryPopup(
            self.categoryEntry,
            lambda: (row[0] for row in self.connection.execute(
                "SELECT name FROM concepts ORDER BY name")))
        self.categoryEntry.pack(side="left", padx=4)
        ttk.Button(fields, text="Add", command=self.add).pack(side="left", padx=4)
        ttk.Button(fields, text="Update selected", command=self.update).pack(side="left", padx=4)
        ttk.Button(fields, text="Delete selected", command=self.delete).pack(side="left")
        tableFrame = ttk.Frame(frame)
        tableFrame.pack(fill="both", expand=True, pady=(6, 0))
        self.table = ttk.Treeview(tableFrame, columns=("id", "pattern", "replacement", "category"), show="headings", selectmode="extended")
        self.tableFilter = TableFilter(frame, self.table)
        self.tableFilter.showCompactSummary(fields)
        self.tableFilter.controls.pack_forget()
        self.tableFilter.showSelectionSummary(frame)
        for column, title, width in (("id", "ID", 60), ("pattern", "Contains", 200), ("replacement", "Reduced concept", 200), ("category", "Category", 150)):
            self.table.heading(column, text=title)
            self.table.column(column, width=width)
        vertical = ttk.Scrollbar(
            tableFrame, orient="vertical", command=self.table.yview)
        horizontal = ttk.Scrollbar(
            tableFrame, orient="horizontal", command=self.table.xview)
        self.table.configure(
            yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self.table.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        tableFrame.rowconfigure(0, weight=1)
        tableFrame.columnconfigure(0, weight=1)
        self.table.bind("<<TreeviewSelect>>", self.select)
        self.table.bind("<Button-1>", self.editCategory, add="+")
        self.load()
    def currentConnection(self):
        if self.connection is self.getConnection(): return True
        messagebox.showerror("Database changed", "Reopen the reduction tool for the active database.", parent=self.window)
        return False
    def load(self):
        self.tableFilter.clear()
        self.tableFilter.setCategoryRowColors(dict(
            self.connection.execute("SELECT name, color FROM concepts")), "category")
        self.categoryEntry.configure(values=("", *(row[0] for row in self.connection.execute("SELECT name FROM concepts ORDER BY name"))))
        for identifier, pattern, replacement, category in self.connection.execute("SELECT id, pattern, replacement, category FROM concept_reduction_rules ORDER BY id"):
            self.table.insert("", "end", iid=str(identifier), values=(identifier, pattern, replacement, category))
        self.tableFilter.load()
    def select(self, event=None):
        selected = self.table.selection()
        if len(selected) != 1: return
        _, pattern, replacement, category = self.table.item(selected[0], "values")
        self.pattern.set(pattern)
        self.replacement.set(replacement)
        self.category.set(category)

from bindClassMixins import bindClassMixins
bindClassMixins(ConceptRulesView, globals())
