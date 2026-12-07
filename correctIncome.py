from datetime import date
import sqlite3
from tkinter import messagebox

from formatAmount import formatAmount


EXPENSE_TYPES = {"gasto", "expense"}
INCOME_TYPES = {"ingreso", "income"}


def incomeCorrectionCandidates(connection, expenseId):
    expense = connection.execute(
        "SELECT id, date, type, description, cents, account "
        "FROM movements WHERE id = ?", (expenseId,)).fetchone()
    if expense is None:
        raise ValueError("The expense no longer exists.")
    if expense[2].casefold() not in EXPENSE_TYPES:
        raise ValueError("Select an expense to correct an income.")
    if expense[4] <= 0:
        raise ValueError("The selected expense has no amount to subtract.")
    if connection.execute(
            "SELECT 1 FROM decomposition_created_movements "
            "WHERE createdMovementId = ?", (expenseId,)).fetchone():
        raise ValueError(
            "Undo the split before correcting this expense.")
    if connection.execute(
            "SELECT 1 FROM income_corrections "
            "WHERE expenseMovementId = ?", (expenseId,)).fetchone():
        raise ValueError("This expense already corrected an income.")
    sourceDate = date.fromisoformat(expense[1])
    rows = connection.execute(
        "SELECT id, date, type, description, cents, account "
        "FROM movements WHERE lower(type) IN ('ingreso', 'income') "
        "AND cents >= ? AND id != ?",
        (expense[4], expenseId)).fetchall()
    return expense, sorted(
        rows, key=lambda row: (
            abs((date.fromisoformat(row[1]) - sourceDate).days),
            -int(row[1].replace("-", "")), row[0]))


def applyIncomeCorrection(connection, expenseId, incomeId):
    with connection:
        expense = connection.execute(
            "SELECT date, type, description, cents, account "
            "FROM movements WHERE id = ?", (expenseId,)).fetchone()
        income = connection.execute(
            "SELECT date, type, description, cents, account "
            "FROM movements WHERE id = ?", (incomeId,)).fetchone()
        if expense is None or expense[1].casefold() not in EXPENSE_TYPES:
            raise ValueError("The expense no longer exists or changed type.")
        if income is None or income[1].casefold() not in INCOME_TYPES:
            raise ValueError("The income no longer exists or changed type.")
        if expense[3] <= 0:
            raise ValueError("The expense no longer has an amount.")
        if income[3] < expense[3]:
            raise ValueError(
                "The income is now smaller than the expense amount.")
        if connection.execute(
                "SELECT 1 FROM decomposition_created_movements "
                "WHERE createdMovementId = ?", (expenseId,)).fetchone():
            raise ValueError(
                "Undo the split before correcting this expense.")
        correctedCents = income[3] - expense[3]
        cursor = connection.execute(
            "UPDATE movements SET cents = ? WHERE id = ? AND cents = ?",
            (correctedCents, incomeId, income[3]))
        if cursor.rowcount != 1:
            raise ValueError("The income changed while the correction was open.")
        cursor = connection.execute(
            "UPDATE movements SET cents = 0 WHERE id = ? AND cents = ?",
            (expenseId, expense[3]))
        if cursor.rowcount != 1:
            raise ValueError("The expense changed while the correction was open.")
        connection.execute(
            "INSERT INTO income_corrections "
            "(expenseMovementId, incomeMovementId, expenseCents, "
            "incomeBeforeCents) VALUES (?, ?, ?, ?)",
            (expenseId, incomeId, expense[3], income[3]))
    return correctedCents


def undoIncomeCorrectionAction(application, expenseId):
    correction = application.connection.execute(
        "SELECT incomeMovementId, expenseCents "
        "FROM income_corrections WHERE expenseMovementId = ?",
        (expenseId,)).fetchone()
    if correction is None:
        return False
    incomeId, expenseCents = correction
    if not messagebox.askyesno(
            "Undo income correction",
            f"Restore expense #{expenseId} to "
            f"{formatAmount(expenseCents)} and add that amount "
            f"back to income #{incomeId}?",
            parent=application.window):
        return False
    try:
        undoIncomeCorrection(
            application.connection, expenseId)
    except (sqlite3.Error, ValueError) as error:
        messagebox.showerror(
            "Undo correction failed", str(error),
            parent=application.window)
        return False
    application.refresh()
    return True


def undoIncomeCorrection(connection, expenseId):
    with connection:
        correction = connection.execute(
            "SELECT incomeMovementId, expenseCents "
            "FROM income_corrections WHERE expenseMovementId = ?",
            (expenseId,)).fetchone()
        if correction is None:
            raise ValueError("The income correction no longer exists.")
        incomeId, expenseCents = correction
        income = connection.execute(
            "SELECT cents FROM movements WHERE id = ?",
            (incomeId,)).fetchone()
        expense = connection.execute(
            "SELECT cents FROM movements WHERE id = ?",
            (expenseId,)).fetchone()
        if income is None or expense is None or expense[0] != 0:
            raise ValueError(
                "One linked movement changed or no longer exists.")
        corrections = connection.execute(
            "SELECT expenseCents, incomeBeforeCents "
            "FROM income_corrections WHERE incomeMovementId = ?",
            (incomeId,)).fetchall()
        expectedIncome = (
            max(before for _, before in corrections)
            - sum(amount for amount, _ in corrections))
        if income[0] != expectedIncome:
            raise ValueError(
                "The income changed after the correction.")
        connection.execute(
            "UPDATE movements SET cents = cents + ? WHERE id = ?",
            (expenseCents, incomeId))
        connection.execute(
            "UPDATE movements SET cents = ? WHERE id = ?",
            (expenseCents, expenseId))
        connection.execute(
            "DELETE FROM income_corrections "
            "WHERE expenseMovementId = ?", (expenseId,))
