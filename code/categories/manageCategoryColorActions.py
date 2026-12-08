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


def saveCategoryColorAction(application, name, color):
    targets = [(application, name)]
    workspace = getattr(application, "tabWorkspace", None)
    applications = (
        getattr(workspace, "databaseApplications", {}).values()
        if workspace is not None else ())
    normalized = normalizeConcept(name)
    for other in applications:
        if other is application:
            continue
        match = next((
            (category, categoryColor)
            for category, categoryColor in other.connection.execute(
                "SELECT name, color FROM concepts")
            if normalizeConcept(category) == normalized), None)
        if match and (match[1] or "").casefold() != color.casefold():
            targets.append((other, match[0]))
    if len(targets) > 1 and not messagebox.askyesno(
            "Update category color",
            f"Update '{name}' to this color in "
            f"{len(targets) - 1} other open database(s)?",
            default="yes", parent=application.window):
        targets = targets[:1]
    try:
        for target, category in targets:
            with target.connection:
                target.connection.execute(
                "UPDATE concepts SET color = ? WHERE name = ?",
                    (color, category))
    except sqlite3.Error as error:
        messagebox.showerror(
            "Color failed", str(error), parent=application.window)
        return False
    for target, category in targets:
        target.categoryColors[category] = color
        target.applyCategoryRowColors()
        target.expenseCategoryChart.setRows(
            target.expenseCategoryChart.rows,
            target.expenseCategoryChart.categories,
            categoryColors=target.categoryColors)
        if hasattr(target, "applyColorMode"):
            target.applyColorMode()
    return True


def setCategoryMergeAction(application, member, target, parent=None):
    try:
        with application.connection:
            application.connection.execute(
                "INSERT INTO category_merges (member, target) "
                "VALUES (?, ?) ON CONFLICT(member) "
                "DO UPDATE SET target = excluded.target",
                (member, target))
    except sqlite3.Error as error:
        messagebox.showerror(
            "Merge failed", str(error),
            parent=parent or application.window)
        return False
    application.refresh()
    return True


def clearCategoryMergeAction(application, member):
    try:
        with application.connection:
            application.connection.execute(
                "DELETE FROM category_merges WHERE member = ?", (member,))
    except sqlite3.Error as error:
        messagebox.showerror(
            "Unmerge failed", str(error), parent=application.window)
        return False
    application.refresh()
    return True
