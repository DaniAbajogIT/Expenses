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


class ProjectsViewActions3Mixin:
    def deleteSelected(self):
        identifiers = [
            int(item) for item in self.table.selection()
            if item != "__new"]
        if not identifiers: return
        if not messagebox.askyesno(
                "Delete projects",
                f"Delete {len(identifiers)} selected project(s) "
                "and unlink their items?",
                parent=self):
            return
        self.closeTableEditor(restore=True)
        try:
            for identifier in identifiers:
                deleteProject(self.connection, identifier)
        except (sqlite3.Error, ValueError) as error:
            messagebox.showerror(
                "Delete project failed", str(error), parent=self)
            return
        self.refresh()
        self.scheduleTableChange()

    def refresh(self):
        if self.editor is not None: return
        if self.orderConnection is not self.connection:
            self.tableFilter.sortColumn = None
            self.orderConnection = self.connection
        self.clearProgressCells()
        self.tableFilter.clear(notify=False)
        rows = projectRows(self.connection)
        for identifier, name, estimated, status, progress, spent, lines, days in rows:
            self.table.insert(
                "", "end", iid=str(identifier),
                values=(
                    name, days, formatAmount(estimated), formatAmount(spent),
                    formatAmount(estimated - spent),
                    f"{spent * 100 / estimated:.1f}%" if estimated else "0%",
                    formatProgress(progress), lines),
                tags=("over" if spent > estimated else "normal",))
        self.ensureDraftRow()
        self.table.tag_configure("over", foreground="#b42318")
        self.loadEditedRows()
        self.updateOrderChoice()
        self.summary.set(
            f" | Projects: {len(rows)}"
            f" | Budget: {formatAmount(sum(row[2] for row in rows))}"
            f" | Spent: {formatAmount(sum(row[5] for row in rows))}"
            f" | Remaining: {formatAmount(sum(row[2] - row[5] for row in rows))}"
            " | New row")
        self.scheduleProgressCells()

    def updateOrderChoice(self):
        mode = getProjectOrderMode(self.connection)
        self.orderChoice.set({
            "manual": "OrderByTime",
            "progressAscending": "OrderByStatus",
            "progressDescending": "OrderByProgressDescending",
        }[mode])

    def scheduleProgressCells(self, event=None):
        if self.progressSchedule is not None:
            try: self.after_cancel(self.progressSchedule)
            except tk.TclError: pass
        self.progressSchedule = self.after_idle(
            self.drawProgressSchedule)

    def drawProgressSchedule(self):
        self.progressSchedule = None
        if self.winfo_exists(): self.drawProgressCells()

    def cancelProgressSchedule(self, event):
        if event.widget is not self or self.progressSchedule is None:
            return
        self.after_cancel(self.progressSchedule)
        self.progressSchedule = None

    def clearProgressCells(self):
        for cell in self.progressCells: cell.destroy()
        self.progressCells = []

    def drawProgressCells(self, event=None):
        self.clearProgressCells()
        if not self.winfo_exists() or self.editor is not None: return
        for item in self.table.get_children():
            if item == "__new": continue
            for column in ("spentPercent", "progress"):
                bounds = self.table.bbox(item, column)
                if not bounds: continue
                self.createProgressCell(item, column, bounds)

    def createProgressCell(self, item, column, bounds):
        x, y, width, height = bounds
        if width < 20 or height < 16: return
        if self.table.identify_region(x + 1, y + 1) not in (
                "nothing", "", "cell"):
            return
        value = self.table.set(item, column).strip()
        try:
            percentage = max(
                0, float(value.removesuffix("%").replace(",", ".")))
        except ValueError:
            percentage = 0
        overBudget = (
            column == "spentPercent"
            and percentage > 100)
        cell = tk.Canvas(
            self.table, width=width, height=height,
            background="white", highlightthickness=0)
        cell.create_rectangle(
            2, 3, width - 2, height - 3,
            fill="#fde8e7" if overBudget else "#e4eee6",
            outline="#d92d20" if overBudget else "#b7d0bc", width=1)
        fillWidth = max(
            0, (width - 4) * min(percentage, 100) / 100)
        if fillWidth:
            cell.create_rectangle(
                2, 3, 2 + fillWidth, height - 3,
                fill="#d92d20" if overBudget else "#45a85a",
                outline="")
        cell.create_text(
            width // 2, height // 2, text=value,
            fill="#b42318" if overBudget else "#153d20",
            font=("TkDefaultFont", 8, "bold"))
        cell.place(x=x, y=y, width=width, height=height)
        cell.bind(
            "<Button-1>",
            lambda event, selected=item:
                self.table.selection_set(selected))
        cell.bind(
            "<Double-Button-1>",
            lambda event, selected=item, selectedColumn=column:
                self.openProjectItem(selected))
        cell.bind(
            "<Triple-Button-1>",
            lambda event, selected=item:
                self.openProjectItem(selected))
        self.progressCells.append(cell)

    def selectProjectMaterial(self, projectId, materialId=None):
        if projectId not in {
                int(item) for item in self.table.get_children()
                if item != "__new"}:
            return
        self.table.selection_set(str(projectId))
        self.table.see(str(projectId))
        self.onOpenProject(projectId, materialId)
