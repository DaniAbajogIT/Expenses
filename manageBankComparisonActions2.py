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


class BankComparisonViewActions2Mixin:
    def changeChildDatabase(self, event=None):
        name = self.childDatabase.get()
        if not name: return
        if name == self.IMPORT_CLIPBOARD:
            self.openClipboardImport()
            return
        if name == self.SELECT_DATABASE:
            self.openDatabase()
            return
        self.loadComparisonRows(self.databaseChoices[name])

    def loadComparisonRows(self, connection):
        self.window.configure(cursor="watch")
        self.window.update_idletasks()
        try:
            rows = list(reversed(getMovements(connection)))
            if not rows:
                messagebox.showinfo(
                    "Compare Database", "The child database contains no movements.",
                    parent=self.window)
                return
            lines = ["Date\tDescription\tAmount\tAccount"]
            for _, movementDate, movementType, description, cents, account in rows:
                signed = abs(cents) if movementType in ("Ingreso", "Income") else -abs(cents)
                lines.append(
                    f"{movementDate}\t{description}\t{signed / 100:.2f}\t{account}")
            self.text.delete("1.0", "end")
            self.text.insert("1.0", "\n".join(lines))
            self.hasHeaders.set(True)
            self.prepareTable()
            self.table.selection_set(self.table.get_children())
            self.compare()
        finally:
            self.window.configure(cursor="")

    def openClipboardImport(self):
        if self.temporaryConnection is not None:
            self.temporaryConnection.close()
        self.temporaryConnection = openDatabase(":memory:")
        connection = self.temporaryConnection
        def imported():
            if connection is not self.temporaryConnection: return
            label = "Imported table"
            self.databaseChoices[label] = connection
            self.childPicker.configure(values=tuple(dict.fromkeys((
                *self.databaseChoices, self.IMPORT_CLIPBOARD,
                self.SELECT_DATABASE))))
            self.childDatabase.set(label)
            self.loadComparisonRows(connection)
            self.notebook.select(review)
        self.temporaryImport = GenericView(
            self.window, lambda: connection, imported,
            title="Import new comparison")

    def openDatabase(self):
        path = filedialog.askopenfilename(
            parent=self.window, title="Select database",
            filetypes=(("SQLite database", "*.sqlite3 *.db"), ("All files", "*.*")))
        if not path: return
        try:
            activePath = self.activeConnection.execute(
                "PRAGMA database_list").fetchone()[2]
            connection = (self.activeConnection
                          if activePath and Path(path).resolve() == Path(activePath).resolve()
                          else openExistingDatabase(path))
            oldConnection = self.selectedConnection
            self.selectedConnection = connection
            self.ownedConnection = connection is not self.activeConnection
            label = Path(path).name
            values = (*self.databaseChoices, label, self.IMPORT_CLIPBOARD,
                      self.SELECT_DATABASE)
            self.childPicker.configure(values=tuple(dict.fromkeys(values)))
            self.databaseChoices[label] = connection
            self.childDatabase.set(label)
            self.changeChildDatabase()
            if oldConnection is not self.activeConnection and oldConnection is not connection:
                oldConnection.close()
        except (sqlite3.Error, OSError, ValueError) as error:
            messagebox.showerror("Cannot open database", str(error),
                                 parent=self.window)

    def close(self):
        if self.ownedConnection: self.selectedConnection.close()
        if self.temporaryConnection is not None: self.temporaryConnection.close()
        self.window.destroy()

    def comparisonInput(self):
        dateColumn = self.fields["date"].current() - 1
        dates = tuple(self.table.set(str(index), str(dateColumn)) for index in range(len(self.rows))) if dateColumn >= 0 else ()
        return (self.getSource(), tuple(self.fields[key].current() for key in ("date", "description", "amount", "account")),
                tuple(self.table.selection()), dates, self.excludeLastDay.get())

    def compare(self):
        self.resetComparison()
        try:
            result = self.prepareComparison()
        except (ValueError, sqlite3.Error) as error:
            messagebox.showerror("Cannot compare", str(error), parent=self.window)
            return
        self.renderComparison(result)

    def resetComparison(self):
        self.review = None
        self.bankRows = []
        self.differences = []
        self.actions = []
        self.planned.clear()
        self.differencesFilter.clear()
        self.updatePlan()
        self.comparisonSummary.set("No current comparison. Prepare the bank table and choose Compare.")
        self.comparisonScope.set("")
        for variable in self.comparisonValues.values(): variable.set("—")
