import json
import sqlite3
from datetime import date, timedelta
from tkinter import messagebox

from planBudgetPeriods import (
    BudgetPeriod, formatPeriodEnd, formatPeriodStart, parsePeriodEnd,
    parsePeriodStart, planBudgetPeriods, updateAutomaticEnds)
from showConceptRules import normalizeConcept
from suggestBudgetName import suggestBudgetName
from validateDate import validateDate


def saveBudgetPeriodAction(application, startDate, endDate, parent=None, name=None, periodId=None):
    try:
        if name is not None and not name.strip():
            raise ValueError("Enter a budget name.")
        name = name.strip() if name is not None else None
        startDate = parseBudgetDate(startDate)
        endReference = (
            date.fromisoformat(startDate) if startDate else None)
        endDate = parseBudgetDate(
            endDate, endReference, isEnd=True)
        if startDate and endDate and startDate > endDate:
            raise ValueError(
                "The end date must be on or after the start date.")
    except (TypeError, ValueError) as error:
        messagebox.showerror(
            "Invalid budget period", str(error),
            parent=parent or application.window)
        return False
    connection = application.connection
    try:
        query = "SELECT id, startDate, endDate, name, autoEnd FROM category_budget_periods ORDER BY id"
        periods = list(connection.execute(query))
        if name is None: name = suggestBudgetName(period[3] for period in periods)
        planned, updates, needsWarning = planBudgetPeriods(periods, periodId, startDate, endDate, endDate is None, name)
        if needsWarning:
            lines = []
            for old, pieces in updates:
                before = (
                    f"{formatPeriodStart(old.start) or 'From beginning'} - "
                    f"{formatPeriodEnd(old.end) or 'Until the end'}")
                after = ", ".join(
                    f"{formatPeriodStart(piece.start) or 'From beginning'} - "
                    f"{formatPeriodEnd(piece.end) or 'Until the end'}"
                    for piece in pieces)
                lines.append(f"{old.name}: {before} -> {after}")
            detail = "\n".join(lines) or "The overlapping dates will be adjusted."
            if not messagebox.askyesno(
                    "Overlapping budgets", f"Other budgets will change:\n\n{detail}\n\nContinue?",
                    parent=parent or application.window):
                return False
        if application.connection is not connection:
            raise ValueError("The active database changed. Try again.")
        with connection:
            if not connection.in_transaction: connection.execute("BEGIN IMMEDIATE")
            if list(connection.execute(query)) != periods:
                raise ValueError("Budgets changed while the dialog was open. Try again.")
            existingIds = {period[0] for period in periods}
            for period in planned:
                values = (formatPeriodStart(period.start), formatPeriodEnd(period.end), period.name, int(period.autoEnd))
                if period.key in existingIds:
                    connection.execute(
                        "UPDATE category_budget_periods SET startDate = ?, endDate = ?, name = ?, autoEnd = ? WHERE id = ?",
                        (*values, period.key))
                else:
                    identifier = connection.execute(
                        "INSERT INTO category_budget_periods (startDate, endDate, name, autoEnd) VALUES (?, ?, ?, ?)",
                        values).lastrowid
                    if period.sourceId is not None:
                        connection.execute(
                            "INSERT INTO category_budgets (category, budgetPeriodId, cents) "
                            "SELECT category, ?, cents FROM category_budgets WHERE budgetPeriodId = ?",
                            (identifier, period.sourceId))
    except (sqlite3.Error, ValueError) as error:
        messagebox.showerror(
            "Budget period", str(error),
            parent=parent or application.window)
        return False
    application.refresh()
    return True


def deleteBudgetPeriodAction(application, period, parent=None, connection=None):
    connection = connection or application.connection
    try:
        if application.connection is not connection: raise ValueError("The active database changed. Try again.")
        query = "SELECT id, startDate, endDate, name, autoEnd FROM category_budget_periods ORDER BY id"
        periods = list(connection.execute(query))
        current = next((row for row in periods if row[0] == period[0]), None)
        if current is None or current[:4] != tuple(period):
            raise ValueError("This budget changed or no longer exists. Try again.")
        count = connection.execute(
            "SELECT COUNT(*) FROM category_budgets WHERE budgetPeriodId = ?", (period[0],)).fetchone()[0]
        if not messagebox.askyesno(
                "Delete budget",
                f"Delete '{period[3]}' ({period[1] or 'From beginning'} - "
                f"{period[2] or 'Until the end'})?\n\n"
                f"This also deletes its {count} category budget amount(s). "
                "Automatic end dates may change.",
                default="no", parent=parent or application.window):
            return False
        if application.connection is not connection: raise ValueError("The active database changed. Try again.")
        remaining = [BudgetPeriod(identifier, parsePeriodStart(start), parsePeriodEnd(end), name, bool(automatic))
                     for identifier, start, end, name, automatic in periods if identifier != period[0]]
        updateAutomaticEnds(remaining)
        with connection:
            if not connection.in_transaction: connection.execute("BEGIN IMMEDIATE")
            if list(connection.execute(query)) != periods:
                raise ValueError("Budgets changed while the dialog was open. Try again.")
            if connection.execute(
                    "SELECT COUNT(*) FROM category_budgets WHERE budgetPeriodId = ?", (period[0],)).fetchone()[0] != count:
                raise ValueError("Budget amounts changed while the dialog was open. Try again.")
            connection.execute("DELETE FROM category_budgets WHERE budgetPeriodId = ?", (period[0],))
            connection.execute("DELETE FROM category_budget_periods WHERE id = ?", (period[0],))
            for other in remaining:
                if other.autoEnd:
                    connection.execute("UPDATE category_budget_periods SET endDate = ? WHERE id = ?",
                                       (formatPeriodEnd(other.end), other.key))
            if not remaining:
                connection.execute(
                    "INSERT INTO app_settings (key, value) VALUES ('budgets_cleared', '1') "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value")
    except (sqlite3.Error, ValueError) as error:
        messagebox.showerror("Delete budget", str(error), parent=parent or application.window)
        return False
    application.refresh()
    return True
