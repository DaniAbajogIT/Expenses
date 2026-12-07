import tkinter as tk
from configureToolWindow import configureToolWindow
from tkinter import messagebox, ttk

from findHeaders import columnNames
from parseBankDate import parseBankDate


class ColumnFilter:
    def __init__(self, owner, column):
        self.owner = owner
        self.column = column
        self.revision = owner.revision
        self.values = sorted({str(owner.table.set(item, column)) for item in owner.items
                              if item not in owner.pinnedItems}, key=owner.getSortKey)
        self.window = tk.Toplevel(owner.table)
        configureToolWindow(
            self.window, f"Filter: {owner.titles[column]}", "760x600")
        self.window.transient(owner.table.winfo_toplevel())
        frame = ttk.Frame(self.window, padding=8)
        frame.pack(fill="both", expand=True)
        sort = ttk.Frame(frame)
        sort.pack(fill="x")
        ttk.Button(sort, text="Sort ascending", command=lambda: self.sort(False)).pack(side="left")
        ttk.Button(sort, text="Sort descending", command=lambda: self.sort(True)).pack(side="left", padx=6)
        self.isDate = column == owner.dateColumn() or owner.titles[column].strip().casefold() in columnNames["date"]
        selected, start, end = owner.columnFilters.get(column, (None, None, None))
        if self.isDate:
            dates = ttk.LabelFrame(frame, text="Date range (inclusive)", padding=6)
            dates.pack(fill="x", pady=6)
            self.start = tk.StringVar(value=start or "")
            self.end = tk.StringVar(value=end or "")
            ttk.Label(dates, text="From").grid(row=0, column=0)
            ttk.Entry(dates, textvariable=self.start, width=14).grid(row=0, column=1, padx=4)
            ttk.Label(dates, text="To").grid(row=0, column=2)
            ttk.Entry(dates, textvariable=self.end, width=14).grid(row=0, column=3, padx=4)
        ttk.Label(frame, text="Values (Ctrl or Shift to select multiple)").pack(anchor="w", pady=(6, 0))
        valuesFrame = ttk.Frame(frame)
        valuesFrame.pack(fill="both", expand=True)
        self.list = tk.Listbox(valuesFrame, selectmode="extended", exportselection=False)
        vertical = ttk.Scrollbar(valuesFrame, orient="vertical", command=self.list.yview)
        self.list.configure(yscrollcommand=vertical.set)
        self.list.pack(side="left", fill="both", expand=True)
        vertical.pack(side="right", fill="y")
        for index, value in enumerate(self.values):
            self.list.insert("end", value if value else "(Empty)")
            if selected is None or value in selected: self.list.selection_set(index)
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", pady=(6, 0))
        ttk.Button(buttons, text="Select all", command=lambda: self.list.selection_set(0, "end")).pack(side="left")
        ttk.Button(buttons, text="Select none", command=lambda: self.list.selection_clear(0, "end")).pack(side="left", padx=6)
        ttk.Button(buttons, text="Cancel", command=self.window.destroy).pack(side="right")
        ttk.Button(buttons, text="Apply", command=self.apply).pack(side="right", padx=6)
        ttk.Button(frame, text="Clear column filter", command=self.clear).pack(anchor="w", pady=(6, 0))

    def sort(self, descending):
        if not self.checkCurrent(): return
        if self.owner.sort(self.column, descending) is not False:
            self.window.destroy()

    def checkCurrent(self):
        if self.owner.revision == self.revision: return True
        messagebox.showerror("Table changed", "The table has changed. Close and reopen the filter.", parent=self.window)
        return False

    def apply(self):
        if not self.checkCurrent(): return
        start = end = None
        if self.isDate:
            try:
                start = parseBankDate(self.start.get()) if self.start.get().strip() else None
                end = parseBankDate(self.end.get()) if self.end.get().strip() else None
                if start and end and start > end: raise ValueError("The start date must not be after the end date.")
            except ValueError as error:
                messagebox.showerror("Invalid range", str(error), parent=self.window)
                return
        selected = {self.values[index] for index in self.list.curselection()}
        if self.owner.setColumnFilter(self.column, None if len(selected) == len(self.values) else selected, start, end):
            self.window.destroy()

    def clear(self):
        if not self.checkCurrent(): return
        if self.owner.setColumnFilter(self.column, None):
            self.window.destroy()
