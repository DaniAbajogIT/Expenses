import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk

from findTransferPairs import deleteTransferPairs, transferPairs
from formatAmount import formatAmount
from getMovements import getMovements
from configureToolWindow import configureToolWindow
from createResponsiveToolbar import createResponsiveToolbar
from filterTable import TableFilter, stripeRows


class TransferPairsView:
    def __init__(self, parent, connection, onChange, databaseChoices=None):
        self.window = tk.Toplevel(parent)
        configureToolWindow(self.window, "Find internal transfers")
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.connection = connection
        self.activeConnection = connection
        self.ownedConnection = False
        self.onChange = onChange
        self.pairs = []
        self.databaseChoices = {}
        for index, (name, database) in enumerate(databaseChoices or [
                ("Active database", connection)], 1):
            label = name if name not in self.databaseChoices else f"{name} #{index}"
            self.databaseChoices[label] = database
        frame = ttk.Frame(self.window, padding=10)
        frame.pack(fill="both", expand=True)
        controls = createResponsiveToolbar(frame)
        self.databaseName = tk.StringVar()
        ttk.Label(controls, text="Database:").pack(side="left")
        picker = ttk.Combobox(
            controls, textvariable=self.databaseName,
            values=tuple(self.databaseChoices), state="readonly", width=28)
        picker.pack(side="left", padx=(4, 8))
        picker.bind("<<ComboboxSelected>>", self.changeDatabase)
        self.databaseName.set(next(
            (name for name, database in self.databaseChoices.items()
             if database is connection), next(iter(self.databaseChoices))))
        ttk.Button(controls, text="Delete Yes",
                   command=lambda: self.setApply(True)).pack(
                       side="left", padx=(12, 0))
        ttk.Button(controls, text="Delete No",
                   command=lambda: self.setApply(False)).pack(
                       side="left", padx=(6, 0))
        self.planSummary = tk.StringVar(value=" |  To delete: 0")
        tableFrame = ttk.Frame(frame)
        tableFrame.pack(fill="both", expand=True, pady=8)
        self.table = ttk.Treeview(
            tableFrame, columns=("expenseDate", "expense", "expenseAmount", "expenseType",
                            "incomeDate", "income", "incomeAmount", "incomeType",
                            "reason", "delete"),
            show="headings", selectmode="extended")
        for column, title, width in (
                ("expenseDate", "Date Expense", 95),
                ("expense", "Description Expense", 240),
                ("expenseAmount", "Amount Expense", 105),
                ("expenseType", "Type Expense", 90),
                ("incomeDate", "Date Income", 95),
                ("income", "Description Income", 240),
                ("incomeAmount", "Amount Income", 105),
                ("incomeType", "Type Income", 90),
                ("reason", "Match", 210), ("delete", "Delete", 65)):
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
        stripeRows(self.table)
        self.tableFilter = TableFilter(frame, self.table)
        self.tableFilter.controls.pack_forget()
        self.tableFilter.showSelectionSummary()
        self.tableFilter.showCompactSummary(controls)
        ttk.Label(controls, textvariable=self.planSummary).pack(
            side="left", padx=(12, 0))
        self.table.bind("<Button-1>", self.toggleApply)
        footer = ttk.Frame(frame)
        footer.pack(fill="x")
        ttk.Button(footer, text="Delete selected pairs",
                   command=self.apply).pack(side="right")
        self.window.bind("<Escape>", lambda event: self.close())
        self.refresh()

    def changeDatabase(self, event=None):
        self.connection = self.databaseChoices[self.databaseName.get()]
        self.refresh()

    def refresh(self):
        self.pairs = transferPairs(getMovements(self.connection))
        for item in self.table.get_children(): self.table.delete(item)
        for index, (expense, income, _distance, reason) in enumerate(self.pairs):
            self.table.insert("", "end", iid=str(index), values=(
                expense[1], f"#{expense[0]} | {expense[3]}",
                formatAmount(abs(expense[4])), expense[2], income[1],
                f"#{income[0]} | {income[3]}",
                formatAmount(abs(income[4])), income[2], reason, "Yes"))
        self.tableFilter.load()
        self.updatePlan()

    def toggleApply(self, event):
        item = self.table.identify_row(event.y)
        if not item: return
        if self.table.column(
                self.table.identify_column(event.x), "id") != "delete":
            return
        self.table.selection_set(item)
        self.setApply(self.table.set(item, "delete") != "Yes")
        return "break"

    def setApply(self, value):
        for item in self.table.selection():
            self.table.set(item, "delete", "Yes" if value else "No")
        self.updatePlan()

    def updatePlan(self):
        count = sum(self.table.set(item, "delete") == "Yes"
                    for item in self.table.get_children()) if hasattr(self, "table") else 0
        if hasattr(self, "planSummary"):
            self.planSummary.set(f" |  To delete: {count}")

    def apply(self):
        selected = [self.pairs[int(item)] for item in self.table.get_children()
                    if self.table.set(item, "delete") == "Yes"]
        if not selected:
            messagebox.showinfo(
                "No pairs", "Mark at least one pair Delete Yes.", parent=self.window)
            return
        if not messagebox.askyesno(
                "Delete internal transfers",
                f"Delete both movements from {len(selected)} matched pairs?",
                parent=self.window): return
        try:
            deleteTransferPairs(self.connection, selected)
        except sqlite3.Error as error:
            messagebox.showerror("Delete failed", str(error), parent=self.window)
            return
        self.onChange()
        self.close()

    def close(self):
        if self.ownedConnection: self.connection.close()
        self.window.destroy()
