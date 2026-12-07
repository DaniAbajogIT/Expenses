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


class ProjectsViewActions2Mixin:
    def finishProjectDrag(self, event=None):
        if not self.dragProjectMoved:
            self.draggedProject = None
            return
        selected = self.draggedProject
        self.draggedProject = None
        self.dragProjectMoved = False
        visible = [item for item in self.table.get_children() if item != "__new"]
        visibleSet = set(visible)
        moved = iter(visible)
        order = [next(moved) if item in visibleSet else item
                 for item in self.tableFilter.items if item != "__new"]
        try:
            saveProjectOrder(self.connection, order)
        except (sqlite3.Error, ValueError) as error:
            messagebox.showerror("Project order failed", str(error), parent=self)
            self.tableFilter.sortColumn = None
            self.refresh()
            return "break"
        self.tableFilter.sortColumn = None
        self.refresh()
        if self.table.exists(selected):
            self.table.selection_set(selected)
            self.table.see(selected)
        self.scheduleTableChange()
        return "break"

    def editCell(self, event):
        if self.table.identify_region(event.x, event.y) != "cell":
            return
        column = self.table.column(
            self.table.identify_column(event.x), "id")
        item = self.table.identify_row(event.y)
        if column == "lines": self.openProjectItems(item)
        elif column in self.editableColumns: self.startEdit(item, column)
        else: self.openProjectItem(item)
        return "break"

    def openProject(self, event):
        item = self.table.identify_row(event.y)
        self.openProjectItem(item)
        return "break"

    def openProjectItem(self, item):
        if not item or item == "__new": return
        if not self.finishEdit(): return
        self.table.selection_set(str(item))
        self.table.see(str(item))
        self.onOpenProject(int(item))

    def openProjectItems(self, item):
        if not item or item == "__new" or self.onOpenTickets is None: return
        if not self.finishEdit(): return
        self.onOpenTickets(int(item))

    def openMenu(self, event):
        item = self.table.identify_row(event.y)
        if not item or item == "__new": return
        if item not in self.table.selection():
            self.table.selection_set(item)
        menu = tk.Menu(self.table, tearoff=False)
        menu.add_command(
            label="Open project",
            command=lambda: self.openProjectItem(item))
        menu.add_command(
            label="Delete project...", command=self.deleteSelected)
        menu.bind("<Unmap>", lambda event: menu.destroy(), add="+")
        menu.post(event.x_root, event.y_root)
        return "break"

    def startEdit(self, item, column):
        if column not in self.editableColumns: return
        bounds = self.prepareTableEdit(item, column, self.finishEdit)
        if not bounds: return
        self.clearProgressCells()
        editor = ttk.Entry(self.table)
        editor.insert(0, self.table.set(item, column))
        self.editor = editor
        self.editorItem = item
        self.editorColumn = column
        self.bindTableEditor(editor, bounds, self.finishEdit, self.cancelEdit)

    def finishEdit(self, event=None):
        if self.editor is None: return True
        if self.closeUnchangedTableEdit():
            self.scheduleProgressCells()
            return True
        editor, item, column = (
            self.editor, self.editorItem, self.editorColumn)
        values = {
            key: self.table.set(item, key)
            for key in self.table["columns"]}
        values[column] = editor.get().strip()
        name = values["project"].strip()
        if not name and item == "__new":
            self.closeTableEditor()
            return True
        identifier = None if item == "__new" else int(item)
        try:
            status, previousProgress = (
                self.connection.execute(
                    "SELECT status, progress FROM projects WHERE id = ?",
                    (identifier,)).fetchone()
                if identifier is not None
                else (PROJECT_STATUSES[0], 0))
            identifier = saveProject(
                self.connection, name,
                values["estimated"], status,
                identifier,
                previousProgress,
                values["days"] or "1")
            savedName, savedDays = self.connection.execute(
                "SELECT name, days FROM projects WHERE id = ?", (identifier,)).fetchone()
        except (sqlite3.Error, ValueError) as error:
            messagebox.showerror(
                "Project failed", str(error), parent=self)
            editor.focus_set()
            return False
        self.closeTableEditor()
        if item == "__new":
            self.refresh()
        else:
            self.table.set(item, "project", savedName)
            self.table.set(item, "days", str(savedDays))
            self.loadEditedRows()
            self.scheduleProgressCells()
        self.lastTableEditItem = str(identifier)
        self.scheduleTableChange()
        return True

    def cancelEdit(self, event=None):
        self.closeTableEditor(restore=True)
        self.refresh()
        return "break"

    def selectedId(self):
        selection = self.table.selection()
        if not selection or selection[0] == "__new": return None
        return int(selection[0])
