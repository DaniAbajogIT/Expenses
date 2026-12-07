import sqlite3
import tkinter as tk
from tkinter import messagebox


def projectTabIds(application, notebook):
    entries = (getattr(application, "projectMaterialTabs", {}) if notebook is application.tabs
               else getattr(application, "projectChartTabs", {}))
    identifiers = {str(frame): identifier for identifier, (frame, _) in entries.items()}
    return [identifiers[tab] for tab in notebook.tabs() if tab in identifiers]


def reorderProjectTabs(application, order):
    for notebook, entries in ((application.tabs, application.projectMaterialTabs),
                              (application.monthlyTabs, application.projectChartTabs)):
        if not order: continue
        first = min(notebook.index(entries[identifier][0]) for identifier in order)
        for offset, identifier in enumerate(order):
            notebook.insert(first + offset, entries[identifier][0])
    application.chartHeader.schedule()


def bindProjectTabOrder(application, notebook):
    state = {"identifier": None, "startX": 0, "order": None, "moved": False}

    def findProject(event):
        try:
            tab = notebook.tabs()[notebook.index(f"@{event.x},{event.y}")]
        except tk.TclError:
            return None
        entries = (getattr(application, "projectMaterialTabs", {}) if notebook is application.tabs
                   else getattr(application, "projectChartTabs", {}))
        return next((identifier for identifier, (frame, _) in entries.items()
                     if str(frame) == tab), None)

    def start(event):
        state["identifier"] = findProject(event)
        state["startX"] = event.x
        state["order"] = projectTabIds(application, application.tabs)
        state["moved"] = False

    def drag(event):
        identifier = state["identifier"]
        if identifier is None or abs(event.x - state["startX"]) < 5: return
        target = findProject(event)
        order = projectTabIds(application, application.tabs)
        if target is None or target == identifier or identifier not in order or target not in order: return
        order.remove(identifier)
        order.insert(projectTabIds(application, application.tabs).index(target), identifier)
        reorderProjectTabs(application, order)
        state["moved"] = True
        return "break"

    def finish(event):
        state["identifier"] = None
        if not state["moved"]: return
        state["moved"] = False
        try:
            application.saveOpenProjectTabs()
        except sqlite3.Error as error:
            reorderProjectTabs(application, state["order"])
            messagebox.showerror("Project tab order failed", str(error), parent=application.window)
        return "break"

    notebook.bind("<ButtonPress-1>", start, add="+")
    notebook.bind("<B1-Motion>", drag, add="+")
    notebook.bind("<ButtonRelease-1>", finish, add="+")
