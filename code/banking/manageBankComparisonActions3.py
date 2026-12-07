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


class BankComparisonViewActions3Mixin:
    def prepareComparison(self):
        if self.loadedSource is None or self.loadedSource != self.getSource():
            raise ValueError("Prepare the table again before comparing.")
        selection = self.table.selection()
        if not selection: raise ValueError("Select the child rows to compare.")
        indices = [self.fields[key].current() - 1 for key in
                   ("date", "description", "amount", "account")]
        if (min(indices[:3]) < 0 or len(set(indices[:3])) != 3
                or (indices[3] >= 0 and indices[3] in indices[:3])):
            raise ValueError(
                "Select distinct columns for date, description and amount.")
        titles = [
            self.tableFilter.titles[column]
            for column in self.table["columns"]]
        dates = []
        for index in range(len(self.rows)):
            dateValue = self.table.set(str(index), str(indices[0]))
            try:
                dates.append(parseBankDate(dateValue))
            except ValueError as error:
                raise ValueError(
                    f"Row {self.rowNumbers[index]}: {error}") from error
        start, end = min(dates), max(dates)
        excludedDate = None
        if self.excludeLastDay.get():
            if start == end:
                raise ValueError(
                    "The statement contains only one day. "
                    "Uncheck Exclude last day to compare it.")
            excludedDate = end
            end = (
                date.fromisoformat(end) - timedelta(days=1)).isoformat()
        eligible = {
            str(index) for index, value in enumerate(dates)
            if value <= end}
        comparedSelection = sorted(
            (item for item in selection if item in eligible), key=int)
        if not comparedSelection:
            raise ValueError(
                "No selected rows remain after excluding the last day.")
        bankRows = []
        for item in comparedSelection:
            index = int(item)
            row = self.rows[index]
            values = [
                row[column] if 0 <= column < len(row) else ""
                for column in indices]
            values[0] = self.table.set(item, str(indices[0]))
            movement = parseMovement(
                (self.rowNumbers[index], *values),
                findZeroType(titles, row))
            bankRows.append((self.rowNumbers[index], movement))
        connection = self.getConnection()
        snapshot, differences = compareBank(
            connection, bankRows, start, end)
        return (
            connection, start, end, snapshot, differences, bankRows,
            comparedSelection, eligible, excludedDate)

    def renderComparison(self, result):
        (connection, start, end, snapshot, differences, bankRows,
         comparedSelection, eligible, excludedDate) = result
        self.review = (connection, self.comparisonInput(), start, end, snapshot)
        self.bankRows = bankRows
        self.differences = differences
        self.actions = [action for action, _, _, _ in differences]
        completeSelection = set(comparedSelection) == eligible
        ambiguous = ambiguousBankChanges(differences)
        self.planned = {index for index, action in enumerate(self.actions)
                        if index not in ambiguous and (action == "Add" or (action == "Delete" and completeSelection))}
        self.differencesFilter.fitted = False
        self.differencesFilter.sortColumn = None
        self.differencesFilter.descending = False
        displayedRows = []
        databaseRows = {row[0]: row for row in snapshot}
        order = sorted(range(len(differences)), key=lambda index: differences[index][2][0],
                       reverse=True)
        priority = {"Add": 0, "Delete": 1, "Already": 2}
        order.sort(key=lambda index: priority.get(differences[index][0], 3))
        for index in order:
            action, reference, movement, match = differences[index]
            movementDate, movementType, description, cents, account = movement
            source = f"Parent #{reference}" if action == "Delete" else f"Child row {reference}"
            if action == "Already":
                matchText = f"Parent #{match}"
                matchedRow = databaseRows[match]
                details = []
                if matchedRow[1] != movementDate: details.append(matchedRow[1])
                if matchedRow[3] != description: details.append(matchedRow[3])
                if details: matchText += f" ({'; '.join(details)})"
            elif match is None: matchText = ""
            values = (
                action, "Yes" if index in self.planned else "No", source, matchText,
                movementDate, movementLabels.get(movementType, movementType), description, account, formatAmount(cents),
            )
            displayedRows.append(values)
            self.differencesTable.insert("", "end", iid=str(index), values=values, tags=(action,) if action != "Already" else ())
        titles = [self.differencesFilter.titles.get(column, self.differencesTable.heading(column, "text")) for column in self.differencesTable["columns"]]
        sizeColumnsToContents(self.differencesTable, titles, displayedRows, minimum=60)
        self.differencesFilter.load()
        matched = sum(action == "Already" for action, _, _, _ in differences)
        summary = f"Period: {start} to {end}    |    Child: {len(bankRows)}/{len(eligible)}    |    Already: {matched}"
        if excludedDate: summary += f"    |    Excluded: {excludedDate}"
        self.comparisonSummary.set(summary)
        scope = []
        if not completeSelection:
            scope.append(
                "Partial child selection: deletions are not preselected")
        if ambiguous:
            scope.append(
                f"Possible ambiguous matches: {len(ambiguous)} "
                "rows not preselected")
        self.comparisonScope.set("  |  ".join(scope))
        self.updateComparisonTotals()
        self.updatePlan()
        self.notebook.select(self.reviewFrame)

    def updateComparisonTotals(self):
        if self.review is None: return
        snapshot = self.review[4]
        bankIncome, bankExpenses, dbIncome, dbExpenses, bankRefunds, dbRefunds = comparisonTotals(self.bankRows, snapshot, self.differences, self.cardRefunds.get())
        projected = projectBankChanges(snapshot, self.plannedChanges())
        projectedDifferences = compareSnapshot(projected, self.bankRows)
        nextBankIncome, nextBankExpenses, nextDbIncome, nextDbExpenses, _, _ = comparisonTotals(self.bankRows, projected, projectedDifferences, self.cardRefunds.get())
        self.refundLabel.set(f"Refunds: {len(bankRefunds)} bank, {len(dbRefunds)} database")
        for name, bank, database, applied in (
            ("Income", bankIncome, dbIncome, nextBankIncome - nextDbIncome),
            ("Expenses", bankExpenses, dbExpenses, nextBankExpenses - nextDbExpenses),
            ("Balance", bankIncome - bankExpenses, dbIncome - dbExpenses,
             nextBankIncome - nextBankExpenses - nextDbIncome + nextDbExpenses),
        ):
            for source, value in (("bank", bank), ("database", database), ("difference", bank - database), ("applied", applied)):
                self.comparisonValues[(name, source)].set(formatAmount(value))
        for index, (action, reference, movement, _) in enumerate(self.differences):
            refund = reference in (dbRefunds if action == "Delete" else bankRefunds)
            self.differencesTable.set(str(index), "type", "Refund" if refund else movementLabels.get(movement[1], movement[1]))
        self.differencesFilter.apply()
