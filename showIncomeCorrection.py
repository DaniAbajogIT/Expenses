import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk

from configureToolWindow import configureToolWindow
from correctIncome import applyIncomeCorrection, incomeCorrectionCandidates
from filterTable import TableFilter
from formatAmount import formatAmount


class IncomeCorrectionView:
    def __init__(self, parent, connection, expenseId, onChange):
        self.window = tk.Toplevel(parent)
        configureToolWindow(
            self.window, "Correct overstated income", "820x420")
        self.window.transient(parent)
        self.connection = connection
        self.expenseId = expenseId
        self.onChange = onChange
        try:
            self.expense, incomes = incomeCorrectionCandidates(
                connection, expenseId)
        except (sqlite3.Error, ValueError) as error:
            messagebox.showerror(
                "Correct income failed", str(error), parent=parent)
            self.window.destroy()
            return
        if not incomes:
            messagebox.showinfo(
                "No matching income",
                "There is no income at least as large as this expense.",
                parent=parent)
            self.window.destroy()
            return
        frame = ttk.Frame(self.window, padding=10)
        frame.pack(fill="both", expand=True)
        ttk.Label(
            frame,
            text=(
                f"Expense #{expenseId}: {self.expense[3]} · "
                f"{formatAmount(self.expense[4])}"),
            font=("TkDefaultFont", 9, "bold")).pack(anchor="w")
        ttk.Label(
            frame,
            text="Select the income that was overstated.").pack(
                anchor="w", pady=(2, 8))
        self.table = ttk.Treeview(
            frame, columns=("date", "description", "current", "result"),
            show="headings", selectmode="browse")
        for column, title, width in (
                ("date", "Date", 100),
                ("description", "Income", 410),
                ("current", "Current amount", 120),
                ("result", "After correction", 120)):
            self.table.heading(column, text=title)
            self.table.column(column, width=width)
        self.table.pack(fill="both", expand=True)
        tableFilter = TableFilter(frame, self.table)
        tableFilter.controls.pack_forget()
        for income in incomes:
            self.table.insert(
                "", "end", iid=str(income[0]),
                values=(
                    income[1], f"#{income[0]} | {income[3]}",
                    formatAmount(income[4]),
                    formatAmount(income[4] - self.expense[4])))
        tableFilter.load()
        self.table.selection_set(str(incomes[0][0]))
        self.table.focus(str(incomes[0][0]))
        actions = ttk.Frame(frame)
        actions.pack(fill="x", pady=(10, 0))
        ttk.Button(
            actions, text="Cancel",
            command=self.window.destroy).pack(side="right")
        ttk.Button(
            actions, text="Set expense to 0 and reduce income",
            command=self.apply).pack(side="right", padx=(0, 8))
        self.window.protocol("WM_DELETE_WINDOW", self.window.destroy)

    def apply(self):
        selection = self.table.selection()
        if not selection:
            messagebox.showinfo(
                "Select income", "Choose the income to reduce.",
                parent=self.window)
            return
        incomeId = int(selection[0])
        income = self.connection.execute(
            "SELECT date, description, cents FROM movements WHERE id = ?",
            (incomeId,)).fetchone()
        if income is None:
            messagebox.showerror(
                "Income changed", "The selected income no longer exists.",
                parent=self.window)
            return
        if not messagebox.askyesno(
                "Correct income",
                f"Set expense #{self.expenseId} "
                f"({formatAmount(self.expense[4])}) and reduce "
                f"income #{incomeId} from {formatAmount(income[2])} "
                f"to {formatAmount(income[2] - self.expense[4])}?",
                parent=self.window):
            return
        try:
            applyIncomeCorrection(
                self.connection, self.expenseId, incomeId)
        except (sqlite3.Error, ValueError) as error:
            messagebox.showerror(
                "Correct income failed", str(error), parent=self.window)
            return
        self.window.destroy()
        self.onChange()
