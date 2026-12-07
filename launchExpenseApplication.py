import sqlite3
import tkinter as tk
from tkinter import messagebox

from getLastDatabase import getLastDatabase
from openDatabase import openDatabase
from openExistingDatabase import openExistingDatabase
from rememberDatabase import getWindowGeometry
from rememberOpenDatabases import getOpenDatabases
from restoreWindowGeometry import restoreWindowGeometry


def launchExpenseApplication(applicationClass):
    window = tk.Tk()
    paths, path = [None], None
    try:
        paths = [path for path in getOpenDatabases() if path.is_file()]
        path = getLastDatabase()
        if path and path.is_file() and path not in paths: paths.append(path)
        if not paths: paths = [None]
        activePath = next(
            (savedPath for savedPath in paths
             if savedPath and path
             and savedPath.resolve() == path.resolve()), None)
        if activePath is not None:
            paths = [activePath, *(
                savedPath for savedPath in paths
                if savedPath != activePath)]
        connection = (
            openExistingDatabase(paths[0])
            if paths[0] else openDatabase(":memory:"))
    except (sqlite3.Error, OSError, ValueError) as error:
        messagebox.showerror(
            "Database error",
            f"{error}\n\nAn empty session will be opened.",
            parent=window)
        try:
            connection = openDatabase(":memory:")
        except sqlite3.Error as fallbackError:
            messagebox.showerror(
                "Database error", str(fallbackError), parent=window)
            window.destroy()
            return
    application = applicationClass(
        window, connection, multiDatabase=True)
    activeTab = application.contentWindow
    pendingPaths = iter(paths[1:])

    def loadNextDatabase():
        savedPath = next(pendingPaths, None)
        if savedPath is None:
            application.databaseTabs.select(activeTab)
            application.activateDatabaseTab()
            return
        try:
            application.addDatabaseTab(
                openExistingDatabase(savedPath), savedPath)
        except (sqlite3.Error, OSError, ValueError) as error:
            messagebox.showerror(
                "Database error",
                f"{savedPath}\n\n{error}", parent=window)
        application.databaseTabs.select(activeTab)
        application.window.config(menu=application.menu)
        application.window.after(50, loadNextDatabase)

    if len(paths) > 1:
        application.window.after(150, loadNextDatabase)
    try:
        savedWindow = getWindowGeometry()
    except (OSError, ValueError) as error:
        messagebox.showwarning(
            "Settings", f"Cannot restore window position: {error}",
            parent=window)
        savedWindow = None
    if savedWindow:
        restoreWindowGeometry(window, savedWindow)
    elif window.tk.call("tk", "windowingsystem") == "win32":
        window.state("zoomed")
    window.mainloop()
