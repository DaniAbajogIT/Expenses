import sqlite3
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

from clearProjectData import clearProjectData
from manageEditHistory import initializeEditHistory
from rememberDatabase import settingsPath
from rememberOpenDatabases import rememberOpenDatabases
from showMonthlySummary import SUMMARY_COLORS


def saveFileAction(application):
    try:
        from refreshApplication import finishAllEditors
        if not finishAllEditors(application): return False
        current = application.connection.execute(
            "PRAGMA database_list").fetchone()[2]
        if not current: return application.saveFileAs()
        application.connection.commit()
        messagebox.showinfo(
            "Save", "The active database is saved.",
            parent=application.window)
        return True
    except sqlite3.Error as error:
        messagebox.showerror(
            "Save failed", str(error), parent=application.window)
        return False


def saveAllFilesAction(
        application, saveDatabase, openExistingDatabase,
        rememberDatabase):
    workspace = (
        getattr(application, "detachedOwner", None)
        or application.tabWorkspace or application)
    applications = list(dict.fromkeys(
        workspace.databaseApplications.values())) \
        if hasattr(workspace, "databaseApplications") else [application]
    for child in workspace.window.winfo_children():
        if not isinstance(child, tk.Toplevel): continue
        detached = getattr(child, "detachedApplication", None)
        if detached is not None and detached not in applications:
            applications.append(detached)
    for current in applications:
        from refreshApplication import finishAllEditors
        if not finishAllEditors(current):
            return False
        path = current.connection.execute(
            "PRAGMA database_list").fetchone()[2]
        if not path:
            if not saveFileAsAction(
                    current, saveDatabase, openExistingDatabase,
                    rememberDatabase):
                return False
            continue
        try:
            current.connection.commit()
        except sqlite3.Error as error:
            messagebox.showerror(
                "Save all failed", str(error), parent=current.window)
            return False
    messagebox.showinfo(
        "Save all", f"All {len(applications)} databases are saved.",
        parent=application.window)
    return True


def saveFileAsAction(
        application, saveDatabase, openExistingDatabase,
        rememberDatabase):
    from manageDatabaseFiles import activateDatabase
    from refreshApplication import finishAllEditors
    if not finishAllEditors(application): return False

    path = filedialog.asksaveasfilename(
        parent=application.window, title="Save database",
        initialfile="movements.sqlite3", defaultextension=".sqlite3",
        filetypes=(("SQLite database", "*.sqlite3"),),
        confirmoverwrite=True)
    if not path: return False
    try:
        current = application.connection.execute(
            "PRAGMA database_list").fetchone()[2]
        if (current
                and Path(path).resolve() == Path(current).resolve()):
            messagebox.showinfo(
                "Save", "The active database is already saved.",
                parent=application.window)
            return True
        target = Path(path).resolve()
        workspace = application.tabWorkspace
        applications = (
            workspace.databaseApplications.values()
            if workspace is not None else (application,))
        for openApplication in applications:
            if openApplication is application: continue
            openPath = openApplication.connection.execute(
                "PRAGMA database_list").fetchone()[2]
            if openPath and Path(openPath).resolve() == target:
                messagebox.showerror(
                    "Save failed",
                    "The destination database is open in another tab. "
                    "Close it before overwriting.",
                    parent=application.window)
                return False
        saveDatabase(application.connection, path, overwrite=True)
        connection = openExistingDatabase(path)
        try:
            rememberDatabase(path)
        except OSError:
            connection.close()
            raise
        activateDatabase(application, connection, False)
        messagebox.showinfo(
            "Save", "The saved copy is now the active database.",
            parent=application.window)
        return True
    except (sqlite3.Error, OSError, ValueError) as error:
        messagebox.showerror(
            "Save failed", str(error), parent=application.window)
    return False


def confirmTemporaryAction(application):
    if (not application.isTemporary
            or application.connection.total_changes
            <= application.temporaryChangeBaseline):
        return True
    answer = messagebox.askyesnocancel(
        "Unsaved database",
        "The new database contains unsaved changes. "
        "Save it before continuing?",
        parent=application.window)
    if answer is None: return False
    return application.saveFile() if answer else True


def closeAction(application):
    from refreshApplication import finishAllEditors
    if not finishAllEditors(application): return
    if not application.confirmTemporary(): return
    application.rememberWindow()
    application.connection.close()
    application.window.destroy()
