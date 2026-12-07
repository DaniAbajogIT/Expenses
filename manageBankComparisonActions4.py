import sqlite3
import tkinter as tk
from datetime import date, timedelta
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from compareBank import ambiguousBankChanges, applyBankChanges, compareBank, compareSnapshot, comparisonTotals, projectBankChanges
from configureToolWindow import configureToolWindow
from createResponsiveToolbar import createResponsiveToolbar
from filterTable import TableFilter, sizeColumnsToContents, stripeRows
from formatAmount import formatAmount
from getMovements import getMovements
from openExistingDatabase import openExistingDatabase
from openDatabase import openDatabase
from parseBankDate import parseBankDate
from parseMovement import findZeroType, parseMovement
from saveMovement import movementLabels
from showGeneric import GenericView


class BankComparisonViewActions4Mixin:
    def setApply(self, value):
        if self.review is None:
            messagebox.showinfo("Compare first", "Compare the bank table before selecting changes.", parent=self.window)
            return
        skipped = 0
        for item in self.differencesTable.selection():
            index = int(item)
            if value and self.actions[index] == "Already":
                skipped += 1
                continue
            if value: self.planned.add(index)
            else: self.planned.discard(index)
            self.differencesTable.set(item, "planned", "Yes" if value else "No")
        self.differencesFilter.apply()
        self.updatePlan()
        self.updateComparisonTotals()
        if skipped:
            messagebox.showinfo("No action", f"{skipped} selected Already rows need no change. Set Add or Set Delete first.", parent=self.window)

    def setAction(self, action):
        if self.review is None:
            messagebox.showinfo("Compare first", "Compare the bank table before setting actions.", parent=self.window)
            return
        skipped = 0
        for item in self.differencesTable.selection():
            index = int(item)
            original, _, _, _ = self.differences[index]
            if (action == "Add" and original == "Delete") or (action == "Delete" and original == "Add"):
                skipped += 1
                continue
            self.actions[index] = action
            self.differencesTable.set(item, "action", action)
            self.differencesTable.item(item, tags=(action,))
        if self.differencesFilter.sortColumn is None:
            self.differencesFilter.items.sort(
                key=lambda item: self.actions[int(item)] == "Already")
        self.differencesFilter.apply()
        self.updatePlan()
        self.updateComparisonTotals()
        if skipped:
            messagebox.showinfo("Action unavailable", f"{skipped} selected rows have no {'bank row to add' if action == 'Add' else 'matched database row to delete'}.", parent=self.window)

    def updatePlan(self):
        additions = sum(self.actions[index] == "Add" for index in self.planned)
        removals = len(self.planned) - additions
        self.planSummary.set(
            f" |  To add: {additions}  |  To delete: {removals}")

    def plannedChanges(self):
        changes = []
        for index in sorted(self.planned):
            original, reference, movement, match = self.differences[index]
            action = self.actions[index]
            if action == "Delete" and original == "Already": reference = match
            changes.append((action, reference, movement, match))
        return changes

    def acceptChanges(self):
        if self.review is None or not self.planned:
            messagebox.showinfo("No planned changes", "Compare the table and plan the changes to apply.", parent=self.window)
            return
        connection, inputs, start, end, snapshot = self.review
        if self.getConnection() is not connection or self.comparisonInput() != inputs:
            messagebox.showerror("Comparison changed", "The table, selection, period or database changed. Compare again.", parent=self.window)
            return
        changes = self.plannedChanges()
        duplicateAdds = sum(self.actions[index] == "Add" and self.differences[index][0] == "Already" for index in self.planned)
        additions = sum(action == "Add" for action, _, _, _ in changes)
        removals = len(changes) - additions
        accountNote = "child accounts kept for additions" if inputs[1][3] > 0 else "additions have no account"
        question = (f"Period: {start} to {end} inclusive\n{accountNote}\n"
                    f"Child rows compared: {len(self.bankRows)}\n\n"
                    f"Add {additions} movements and permanently remove {removals} movements from the active database?")
        if duplicateAdds: question += f"\n\n{duplicateAdds} additions already match database movements and may be duplicates."
        if not messagebox.askyesno("Accept changes", question, parent=self.window):
            return
        try:
            if self.getConnection() is not connection or self.comparisonInput() != inputs:
                raise ValueError("The table, selection, period or database changed. Compare again.")
            applyBankChanges(connection, start, end, snapshot, changes)
        except (ValueError, sqlite3.Error) as error:
            messagebox.showerror("Changes not applied", str(error), parent=self.window)
            return
        self.onImport()
        messagebox.showinfo("Changes applied", f"Added {additions} movements and removed {removals} movements.", parent=self.window)
        self.window.destroy()
