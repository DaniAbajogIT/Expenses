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








from manageCategoryColorActions import (
    saveCategoryColorAction,
    setCategoryMergeAction,
    clearCategoryMergeAction)

def renameCategoryAction(application, old, new):
    new = new.strip()
    if not normalizeConcept(new):
        messagebox.showerror(
            "Invalid category",
            "Enter a category containing letters or numbers.",
            parent=application.window)
        return False
    if any(
            name != old
            and normalizeConcept(name) == normalizeConcept(new)
            for name in application.categoryNames):
        messagebox.showerror(
            "Invalid category", "This category already exists.",
            parent=application.window)
        return False
    try:
        with application.connection:
            application.connection.execute(
                "UPDATE concept_categories SET category = ? "
                "WHERE category = ?", (new, old))
            application.connection.execute(
                "UPDATE concept_reduction_rules SET category = ? "
                "WHERE category = ?", (new, old))
            application.connection.execute(
                "UPDATE category_merges SET member = ? WHERE member = ?",
                (new, old))
            application.connection.execute(
                "UPDATE category_merges SET target = ? WHERE target = ?",
                (new, old))
            application.connection.execute(
                "UPDATE category_budgets SET category = ? "
                "WHERE category = ?", (new, old))
            application.connection.execute(
                "UPDATE concepts SET name = ? WHERE name = ?", (new, old))
            if old in application.categoryUserOrder:
                order = [new if name == old else name for name in application.categoryUserOrder]
                application.connection.execute(
                    "UPDATE app_settings SET value = ? WHERE key = 'view_categoryUserOrder'",
                    (json.dumps(order, ensure_ascii=False),))
    except sqlite3.Error as error:
        messagebox.showerror(
            "Rename category failed", str(error),
            parent=application.window)
        return False
    if old in application.disabledExpenseCategories:
        application.disabledExpenseCategories.remove(old)
        application.disabledExpenseCategories.add(new)
        application.saveDisabledSetting(
            "disabled_expense_categories",
            application.disabledExpenseCategories)
    if old in application.categoryUserOrder:
        application.categoryUserOrder = order
    application.renameCategoryEntry.place_forget()
    application.refresh()
    return True


def deleteCategoryAction(application):
    selection = application.availableConcepts.selection()
    if not selection or selection[0] == "__new": return
    name = application.availableConcepts.set(selection[0], "name")
    connection = application.connection
    if not messagebox.askyesno(
            "Delete category",
            f"Delete '{name}' and remove it from all assigned concepts?",
            parent=application.window):
        return
    if application.connection is not connection:
        messagebox.showerror(
            "Delete category",
            "The active database changed. Try again.",
            parent=application.window)
        return
    try:
        with connection:
            connection.execute(
                "UPDATE concept_categories SET category = '' "
                "WHERE category = ?", (name,))
            connection.execute(
                "UPDATE concept_reduction_rules SET category = '' "
                "WHERE category = ?", (name,))
            connection.execute(
                "DELETE FROM category_merges "
                "WHERE member = ? OR target = ?", (name, name))
            connection.execute(
                "DELETE FROM category_budgets WHERE category = ?", (name,))
            connection.execute(
                "DELETE FROM concepts WHERE name = ?", (name,))
    except sqlite3.Error as error:
        messagebox.showerror(
            "Delete category failed", str(error),
            parent=application.window)
        return
    application.refresh()


def addConceptNamesAction(application, names):
    keys = [normalizeConcept(name) for name in names]
    if not all(keys):
        messagebox.showerror(
            "Invalid category",
            "Enter a category containing letters or numbers.",
            parent=application.window)
        return False
    existing = {
        normalizeConcept(name)
        for name, in application.connection.execute(
            "SELECT name FROM concepts")}
    if len(set(keys)) != len(keys) or existing.intersection(keys):
        messagebox.showerror(
            "Invalid category", "This category already exists.",
            parent=application.window)
        return False
    try:
        with application.connection:
            application.connection.executemany(
                "INSERT INTO concepts (name) VALUES (?)",
                ((name,) for name in names))
    except sqlite3.Error as error:
        messagebox.showerror(
            "Category failed", str(error), parent=application.window)
        return False
    if application.categoryOrderMode == "user":
        order = [
            name for name in application.categoryUserOrder
            if name in application.categoryNames]
        order.extend(name for name in names if name not in order)
        if application.viewSettings.saveMany(
                {"categoryUserOrder": order,
                 "categoryOrderMode": "user"}):
            application.categoryUserOrder = order
    application.loadAvailableConcepts()
    return True
