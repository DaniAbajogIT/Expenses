import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk
from createChartControls import createTabToolbar
from filterTable import TableFilter
from formatAmount import formatAmount
from formatProgress import formatProgress
from manageProjects import (
    PROJECT_STATUSES, deleteProject, projectRows, saveProject)
from projectTickets.createProjectOrderChoice import createProjectOrderChoice
from projectTickets.loadProjectData import getProjectOrderMode
from projectTickets.manageTableEditing import TableEditing, guardTableEdit
from projectTickets.saveProjectData import saveProjectOrder, saveProjectOrderMode


class ProjectTableFilter(TableFilter):
    def __init__(self, view, table):
        self.view = view
        super().__init__(view, table)

    def sort(self, column, descending=None):
        if column == "project":
            self.view.changeProjectOrder("manual")
        elif column == "progress":
            current = getProjectOrderMode(self.view.connection)
            if descending is None:
                descending = current == "progressAscending"
            self.view.changeProjectOrder(
                "progressDescending"
                if descending else "progressAscending")
        else:
            super().sort(column, descending)


class ProjectsViewActions1Mixin:
    def __init__(
            self, parent, connection, onChange, onOpenProject,
            onOpenTickets=None, deferRefresh=False):
        super().__init__(parent)
        self.connection = connection
        self.orderConnection = connection
        self.onChange = onChange
        self.onOpenProject = onOpenProject
        self.onOpenTickets = onOpenTickets
        self.editor = None
        self.editorItem = self.editorColumn = None
        self.progressCells = []
        self.progressSchedule = None
        self.draggedProject = self.dragProjectY = None
        self.dragProjectMoved = False
        controls = createTabToolbar(self, pady=(0, 6))
        self.tabControls = controls
        ttk.Button(
            controls, text="New project...",
            command=self.createNewProject).pack(side="left", padx=(0, 6))
        ttk.Button(
            controls, text="Delete projects",
            command=self.deleteSelected).pack(side="left")
        self.orderChoice = createProjectOrderChoice(controls, self.selectProjectOrder, descending=True)
        self.summary = tk.StringVar()
        ttk.Label(
            controls, textvariable=self.summary).pack(
                side="left", padx=(12, 0))
        self.table = ttk.Treeview(
            self, columns=(
                "project", "days", "estimated", "spent", "remaining",
                "spentPercent", "progress", "lines"),
            show="headings", selectmode="extended")
        for column, title, width in (
                ("project", "Project", 320),
                ("days", "Days", 65),
                ("estimated", "Budget", 120),
                ("spent", "Spent", 120),
                ("remaining", "Remaining", 120),
                ("spentPercent", "% Spent", 75),
                ("progress", "Progress", 75),
                ("lines", "Items", 70)):
            self.table.heading(column, text=title)
            self.table.column(
                column, width=width,
                anchor="e" if column in (
                    "estimated", "days", "spent", "spentPercent",
                    "remaining", "progress",
                    "lines") else "w")
        self.table.pack(fill="both", expand=True)
        self.tableFilter = ProjectTableFilter(self, self.table)
        self.tableFilter.controls.pack_forget()
        self.tableFilter.showTableCompactSummary(controls)
        self.table.bind("<Button-1>", self.startProjectDrag, add="+")
        self.table.bind("<B1-Motion>", self.dragProject, add="+")
        self.table.bind("<ButtonRelease-1>", self.finishProjectDrag, add="+")
        self.table.bind("<Double-Button-1>", self.editCell, add="+")
        self.table.bind(
            "<ButtonRelease-1>", self.editProjectClick, add="+")
        self.table.bind("<Triple-Button-1>", self.openProject)
        self.table.bind("<Return>", self.editSelection)
        self.table.bind("<Button-3>", self.openMenu)
        self.bind("<Map>", self.scheduleProgressCells, add="+")
        self.bind("<Destroy>", self.cancelProgressSchedule, add="+")
        self.table.bind(
            "<Configure>", self.scheduleProgressCells, add="+")
        self.table.bind(
            "<ButtonRelease-1>", self.scheduleProgressCells, add="+")
        self.table.bind(
            "<MouseWheel>", self.scheduleProgressCells, add="+")
        if not deferRefresh: self.refresh()

    def page(self):
        return self

    def editProjectClick(self, event):
        if self.dragProjectMoved: return
        return self.editCell(event)

    def editSelection(self, event=None):
        item = next(iter(self.table.selection()), "__new")
        self.startEdit(item, "project")
        return "break"

    def createNewProject(self):
        from tkinter import simpledialog
        name = simpledialog.askstring(
            "New project", "Project name:",
            parent=self)
        if name and name.strip():
            try:
                saveProject(
                    self.connection, name.strip(),
                    "0", PROJECT_STATUSES[0], None, "0", "1")
            except (sqlite3.Error, ValueError) as error:
                messagebox.showerror(
                    "Project failed", str(error), parent=self)
                return
            self.refresh()
            self.scheduleTableChange()

    def selectProjectOrder(self, event=None):
        mode = {
            "OrderByTime": "manual",
            "OrderByStatus": "progressAscending",
            "OrderByProgressDescending": "progressDescending",
        }[self.orderChoice.get()]
        self.changeProjectOrder(mode)

    def changeProjectOrder(self, mode):
        if not self.finishEdit():
            self.updateOrderChoice()
            return
        try:
            saveProjectOrderMode(self.connection, mode)
        except (sqlite3.Error, ValueError) as error:
            messagebox.showerror("Project order failed", str(error), parent=self)
            self.updateOrderChoice()
            return
        self.tableFilter.sortColumn = None
        self.refresh()
        self.scheduleTableChange()

    def startProjectDrag(self, event):
        self.draggedProject = None
        self.dragProjectMoved = False
        if event.state & 5 or self.table.identify_region(event.x, event.y) != "cell": return
        item = self.table.identify_row(event.y)
        if not item or item == "__new": return
        if not self.finishEdit(): return "break"
        self.draggedProject = item
        self.dragProjectY = event.y

    def dragProject(self, event):
        if self.draggedProject is None or abs(event.y - self.dragProjectY) < 4: return
        visible = [item for item in self.table.get_children() if item != "__new"]
        target = self.table.identify_row(event.y)
        if target == "__new" and visible: target = visible[-1]
        if not target or target == self.draggedProject or target not in visible: return
        self.table.move(self.draggedProject, "", visible.index(target))
        self.dragProjectMoved = True
        self.clearProgressCells()
        self.scheduleProgressCells()
        return "break"
