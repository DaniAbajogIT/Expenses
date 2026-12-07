import sqlite3
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

from clearProjectData import clearProjectData
from manageEditHistory import initializeEditHistory
from rememberDatabase import settingsPath
from rememberOpenDatabases import rememberOpenDatabases
from showMonthlySummary import SUMMARY_COLORS


def openFileAction(
        application, openExistingDatabase, rememberDatabase):
    from manageDatabaseFiles import activateDatabase

    path = filedialog.askopenfilename(
        parent=application.window, title="Open database",
        filetypes=(
            ("SQLite database", "*.sqlite3 *.db"),
            ("All files", "*.*")))
    if not path: return
    if application.tabWorkspace is not None:
        openDatabaseInWorkspace(application, path, openExistingDatabase)
        return
    if not application.confirmTemporary(): return
    try:
        connection = openExistingDatabase(path)
        try:
            rememberDatabase(path)
        except OSError:
            connection.close()
            raise
        activateDatabase(application, connection, False)
    except (sqlite3.Error, OSError, ValueError) as error:
        messagebox.showerror(
            "Open failed", str(error), parent=application.window)


def openDatabaseInWorkspace(
        application, path, openExistingDatabase):
    try:
        connection = openExistingDatabase(path)
        workspace = application.tabWorkspace
        replaceable = (
            len(workspace.databaseApplications) == 1
            and next(iter(
                workspace.databaseApplications.values())
            ).isEmptyTemporaryDatabase())
        if replaceable:
            current = next(iter(
                workspace.databaseApplications.values()))
            current.connection.close()
            workspace.databaseApplications.clear()
            workspace.databaseTabs.forget(current.contentWindow)
        workspace.addDatabaseTab(connection, path)
    except (sqlite3.Error, OSError, ValueError) as error:
        messagebox.showerror(
            "Open failed", str(error), parent=application.window)


def closeFilesAction(application, openDatabase):
    from manageDatabaseFiles import activateDatabase

    workspace = getattr(application, "detachedOwner", None) or application.tabWorkspace
    applications = list(workspace.databaseApplications.values()) if workspace is not None else [application]
    if workspace is not None:
        applications.extend(
            detached for detached in (
                getattr(child, "detachedApplication", None)
                for child in workspace.window.winfo_children()
                if isinstance(child, tk.Toplevel))
            if detached is not None and detached not in applications)
    for current in applications:
        if (not current.finishCategoryEdit()
                or not current.finishMovementCategoryEdit()
                or not current.finishMovementConceptEdit(refresh=False)
                or not current.confirmTemporary()):
            return
    try:
        connection = openDatabase(":memory:")
    except (sqlite3.Error, OSError, ValueError) as error:
        messagebox.showerror("Close failed", str(error), parent=application.window)
        return
    if workspace is None:
        activateDatabase(application, connection, True)
        try:
            rememberOpenDatabases([])
        except OSError as error:
            messagebox.showwarning(
                "Settings", f"Cannot remember open databases: {error}",
                parent=application.window)
    else:
        for child in workspace.window.winfo_children():
            if isinstance(child, tk.Toplevel):
                try: child.grab_release()
                except tk.TclError: pass
                child.destroy()
        for tab in list(workspace.databaseTabs.tabs()):
            current = workspace.databaseApplications[tab]
            workspace.databaseTabs.forget(tab)
            current.contentWindow.destroy()
        for current in applications:
            current.connection.close()
        workspace.databaseApplications.clear()
        workspace.addDatabaseTab(connection)
        workspace.rememberTabs()
    try:
        settingsPath.unlink(missing_ok=True)
    except OSError as error:
        messagebox.showwarning(
            "Settings", f"Cannot clear the last database: {error}",
            parent=workspace.window if workspace is not None else application.window)
