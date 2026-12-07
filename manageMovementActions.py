import sqlite3
from calendar import monthrange
from datetime import date
from tkinter import messagebox

from acceptDuplicates import acceptDuplicates
from calculateSummary import calculateSummary
from deleteMovements import deleteMovements
from formatAmount import formatAmount
from getMovements import getMovements
from parseBankAmount import parseBankAmount
from rejectDuplicates import rejectDuplicates
from showMovementDecomposition import undoMovementSplit


def moveMovementMonthAction(application, identifier, offset):
    try:
        current = application.connection.execute(
            "SELECT date FROM movements WHERE id = ?",
            (identifier,)).fetchone()
        if current is None:
            raise ValueError("The movement no longer exists.")
        original = date.fromisoformat(current[0])
        monthIndex = original.year * 12 + original.month - 1 + offset
        year, month = divmod(monthIndex, 12)
        moved = date(
            year, month + 1,
            min(original.day, monthrange(year, month + 1)[1]))
        with application.connection:
            application.connection.execute(
                "INSERT OR IGNORE INTO movement_original_dates "
                "(movementId, date) VALUES (?, ?)",
                (identifier, current[0]))
            cursor = application.connection.execute(
                "UPDATE movements SET date = ? WHERE id = ?",
                (moved.isoformat(), identifier))
            if cursor.rowcount != 1:
                raise ValueError("The movement no longer exists.")
    except (sqlite3.Error, ValueError) as error:
        messagebox.showerror(
            "Move date failed", str(error), parent=application.window)
        return
    application.refresh()


def restoreMovementDateAction(application, identifier):
    try:
        original = application.connection.execute(
            "SELECT date FROM movement_original_dates "
            "WHERE movementId = ?", (identifier,)).fetchone()
        if original is None:
            messagebox.showinfo(
                "Restore date", "This movement has not been moved.",
                parent=application.window)
            return
        with application.connection:
            cursor = application.connection.execute(
                "UPDATE movements SET date = ? WHERE id = ?",
                (original[0], identifier))
            if cursor.rowcount != 1:
                raise ValueError("The movement no longer exists.")
            application.connection.execute(
                "DELETE FROM movement_original_dates "
                "WHERE movementId = ?", (identifier,))
    except (sqlite3.Error, ValueError) as error:
        messagebox.showerror(
            "Restore date failed", str(error), parent=application.window)
        return
    application.refresh()


def undoSplitMovementAction(application, movementId):
    if not messagebox.askyesno(
            "Undo split",
            "Delete the split lines and restore the original movement?",
            parent=application.window):
        return
    try:
        with application.connection:
            if not undoMovementSplit(
                    application.connection, movementId):
                raise ValueError(
                    "The original split movement is no longer available.")
    except (sqlite3.Error, ValueError) as error:
        messagebox.showerror(
            "Undo split failed", str(error), parent=application.window)
        return
    application.refresh()


def deleteOneMovementAction(application, identifier):
    if not messagebox.askyesno(
            "Delete movement",
            f"Delete movement #{identifier} from the database?",
            parent=application.window):
        return
    try:
        deleteMovements(application.connection, [identifier])
        application.refresh()
    except sqlite3.Error as error:
        messagebox.showerror(
            "Delete movement failed", str(error),
            parent=application.window)


def acceptDuplicatesAction(application, table=None):
    if table is None: table = application.activeMovementTable()
    selection = table.selection()
    if not selection:
        messagebox.showinfo(
            "Accept movements", "Select the movements to accept.",
            parent=application.window)
        return
    try:
        acceptDuplicates(application.connection, [
            application.movementItem(item)[0] for item in selection])
        application.refresh()
    except sqlite3.Error as error:
        messagebox.showerror(
            "Database error", str(error), parent=application.window)


def rejectDuplicatesAction(application, table=None):
    if table is None: table = application.activeMovementTable()
    selection = table.selection()
    if not selection:
        messagebox.showinfo(
            "Unaccept movements", "Select the movements to accept.",
            parent=application.window)
        return
    try:
        rejectDuplicates(application.connection, [
            application.movementItem(item)[0] for item in selection])
        application.refresh()
    except sqlite3.Error as error:
        messagebox.showerror(
            "Database error", str(error), parent=application.window)


def saveBalanceAdjustmentAction(application):
    connection = application.connection
    try:
        newAdjustment = parseBankAmount(
            application.adjustmentValue.get())
        movements = getMovements(connection)
        current = calculateSummary(movements)[3]
        oldAdjustment = sum(
            row[4] for row in movements
            if row[2] == "Ajuste de saldo")
        if (application.adjustmentConnection is not connection
                or oldAdjustment != application.loadedAdjustment):
            raise ValueError(
                "The saved adjustment changed. "
                "Reopen the database before saving.")
        change = newAdjustment - oldAdjustment
        if not change:
            application.adjustmentValue.set(
                formatAmount(oldAdjustment))
            return True
        if (application.connection is not connection
                or connection.in_transaction):
            raise ValueError(
                "The database changed or has an unfinished "
                "transaction. Try again.")
        with connection:
            connection.execute("BEGIN IMMEDIATE")
            movements = getMovements(connection)
            unchanged = (
                calculateSummary(movements)[3] == current
                and sum(
                    row[4] for row in movements
                    if row[2] == "Ajuste de saldo")
                == oldAdjustment)
            if not unchanged:
                raise ValueError(
                    "The database balance changed. Try again.")
            adjustmentDate = application.period[0] or next(
                (movement[1] for movement in reversed(movements)
                 if movement[2] != "Ajuste de saldo"),
                date.today().isoformat())
            connection.execute(
                "UPDATE movements SET date = ? "
                "WHERE type = 'Ajuste de saldo'",
                (adjustmentDate,))
            connection.execute(
                "INSERT INTO movements "
                "(date, type, description, cents) VALUES (?, ?, ?, ?)",
                (adjustmentDate, "Ajuste de saldo",
                 "Bank balance adjustment", change))
        application.loadedAdjustment = newAdjustment
        application.adjustmentValue.set(
            formatAmount(newAdjustment))
        application.refresh()
        return True
    except (sqlite3.Error, ValueError) as error:
        messagebox.showerror(
            "Balance adjustment failed", str(error),
            parent=application.window)
        return False
