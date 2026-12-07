import sqlite3
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

from clearProjectData import clearProjectData
from manageEditHistory import initializeEditHistory
from rememberDatabase import settingsPath
from rememberOpenDatabases import rememberOpenDatabases
from showMonthlySummary import SUMMARY_COLORS


def newFileAction(application, openDatabase):
    from manageDatabaseFiles import activateDatabase

    if application.tabWorkspace is not None:
        application.tabWorkspace.addDatabaseTab(
            openDatabase(":memory:"))
        return
    if not application.confirmTemporary(): return
    try:
        activateDatabase(application, openDatabase(":memory:"), True)
    except (sqlite3.Error, OSError, ValueError) as error:
        messagebox.showerror(
            "New database failed", str(error),
            parent=application.window)


def clearAllDatabasesAction(application, openDatabase):
    from manageDatabaseFiles import activateDatabase

    workspace = application.tabWorkspace
    if workspace is None:
        if (not application.finishCategoryEdit()
                or not application.finishMovementCategoryEdit()
                or not application.confirmTemporary()):
            return
        if not messagebox.askyesno(
                "Clear workspace",
                "Close the current database and create one unnamed, "
                "unsaved database?",
                parent=application.window):
            return
        activateDatabase(application, openDatabase(":memory:"), True)
        return
    applications = list(workspace.databaseApplications.values())
    for child in applications:
        if (not child.finishCategoryEdit()
                or not child.finishMovementCategoryEdit()
                or not child.finishMovementConceptEdit(refresh=False)
                or not child.confirmTemporary()):
            return
    if not messagebox.askyesno(
            "Clear workspace",
            f"Close all {len(applications)} loaded databases and create "
            "one unnamed, unsaved database?",
            parent=application.window):
        return
    for tab in list(workspace.databaseTabs.tabs()):
        workspace.databaseTabs.forget(tab)
        workspace.databaseApplications[tab].contentWindow.destroy()
    for child in applications:
        child.connection.close()
    workspace.databaseApplications.clear()
    workspace.addDatabaseTab(openDatabase(":memory:"))
    workspace.rememberTabs()


def clearActiveDatabaseAction(application, openDatabase):
    from manageDatabaseFiles import activateDatabase

    if (not application.finishCategoryEdit()
            or not application.finishMovementCategoryEdit()
            or not application.finishMovementConceptEdit(refresh=False)
            or not application.confirmTemporary()):
        return
    if not messagebox.askyesno(
            "Clear active database",
            "Close the active database and replace it with one unnamed, "
            "unsaved database?",
            parent=application.window):
        return
    try:
        activateDatabase(application, openDatabase(":memory:"), True)
    except (sqlite3.Error, OSError, ValueError) as error:
        messagebox.showerror(
            "Clear active database failed", str(error),
            parent=application.window)
    return True


def clearProjectsAction(application):
    connection = application.connection
    counts = {
        table: connection.execute(
            f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        for table in (
            "projects", "project_materials", "products", "tickets",
            "movement_items", "suppliers")}
    if not any(counts.values()):
        messagebox.showinfo(
            "Clear projects",
            "There are no projects, materials, tickets, products or "
            "suppliers to clear.",
            parent=application.window)
        return
    detail = (
        f"{counts['projects']} projects, "
        f"{counts['project_materials']} materials, "
        f"{counts['products']} products, {counts['tickets']} tickets, "
        f"{counts['movement_items']} ticket items and "
        f"{counts['suppliers']} suppliers")
    if not messagebox.askyesno(
            "Clear projects",
            f"Delete {detail} from the active database?\n\n"
            "Bank movements will be kept.",
            parent=application.window):
        return
    try:
        if connection is not application.connection:
            raise ValueError("The active database changed. Try again.")
        clearProjectData(connection)
        application.refresh()
    except (sqlite3.Error, ValueError) as error:
        messagebox.showerror(
            "Clear projects failed", str(error),
            parent=application.window)
        return False
    return True
