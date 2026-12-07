import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk

from createChartControls import createTabToolbar
from filterTable import TableFilter
from filterCategoryPopup import finishPopupFocus
from formatAmount import formatAmount
from formatProgress import formatProgress
from manageProjects import (
    PROJECT_STATUSES, deleteProject, projectRows, saveProject)
from projectTickets.createProjectOrderChoice import createProjectOrderChoice
from projectTickets.loadProjectData import getProjectOrderMode
from projectTickets.manageTableEditing import TableEditing, guardTableEdit
from projectTickets.navigateTableCells import (
    nextEditableCell, revealTableCell)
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
            if descending is None: descending = current == "progressAscending"
            self.view.changeProjectOrder(
                "progressDescending" if descending else "progressAscending")
        else:
            super().sort(column, descending)


from manageProjectViewActions1 import ProjectsViewActions1Mixin
from manageProjectViewActions2 import ProjectsViewActions2Mixin
from manageProjectViewActions3 import ProjectsViewActions3Mixin

class ProjectsView(ProjectsViewActions1Mixin, ProjectsViewActions2Mixin, ProjectsViewActions3Mixin, TableEditing, ttk.Frame):
    editableColumns = ("project", "days")
    draftEntryColumn = "project"


