import sqlite3
from tkinter import messagebox

from showMonthlySummary import SUMMARY_COLORS


editHistoryLimit = 3


def initializeEditHistory(application):
    application.editUndoSnapshots = []
    application.editRedoSnapshots = []
    application.editCurrentSnapshot = application.connection.serialize()
    application.editHistoryChangeCount = application.connection.total_changes
    application.editViewChangeCount = 0


def updateEditHistoryMenu(application):
    menu = getattr(application, "editMenu", None)
    if menu is None: return
    menu.entryconfigure(
        0, state="normal" if application.editUndoSnapshots else "disabled")
    menu.entryconfigure(
        1, state="normal" if application.editRedoSnapshots else "disabled")


def recordEditHistory(application):
    changeCount = application.connection.total_changes
    if changeCount - application.editHistoryChangeCount == application.editViewChangeCount:
        application.editHistoryChangeCount = changeCount
        application.editViewChangeCount = 0
        updateEditHistoryMenu(application)
        return False
    if changeCount == application.editHistoryChangeCount:
        updateEditHistoryMenu(application)
        return False
    snapshot = application.connection.serialize()
    if snapshot == application.editCurrentSnapshot:
        application.editHistoryChangeCount = changeCount
        application.editViewChangeCount = 0
        updateEditHistoryMenu(application)
        return False
    application.editUndoSnapshots.append(
        application.editCurrentSnapshot)
    application.editUndoSnapshots = (
        application.editUndoSnapshots[-editHistoryLimit:])
    application.editRedoSnapshots.clear()
    application.editCurrentSnapshot = snapshot
    application.editHistoryChangeCount = changeCount
    application.editViewChangeCount = 0
    updateEditHistoryMenu(application)
    return True


def finishEditHistoryEditors(application):
    if not application.finishCategoryBudget(): return False
    if not application.finishMovementAmountEdit(refresh=False): return False
    if not application.finishCategoryEdit(): return False
    if not application.finishConceptTextEdit(refresh=False): return False
    if not application.finishMovementCategoryEdit(): return False
    if not application.finishMovementConceptEdit(refresh=False): return False
    return application.finishNewCategory()


def reloadEditHistorySettings(application):
    application.loadTableVisualization()
    application.loadDisabledLegendFilters()
    application.loadRefundSetting()
    application.expenseChartLabels = application.readJsonSetting(
        "expense_chart_labels", {})
    application.expenseCategoryChart.setBarLabels(
        application.expenseChartLabels)
    colors = dict(application.connection.execute(
        "SELECT substr(key, 15), value FROM app_settings "
        "WHERE key LIKE 'general_color_%'"))
    application.monthlyChart.legendColors = dict(SUMMARY_COLORS)
    application.monthlyChart.setLegendColors(colors)
    application.viewSettings.load()


def moveEditHistory(application, direction):
    if not finishEditHistoryEditors(application): return False
    recordEditHistory(application)
    source = application.editUndoSnapshots if direction == "undo" \
        else application.editRedoSnapshots
    target = application.editRedoSnapshots if direction == "undo" \
        else application.editUndoSnapshots
    if not source: return False
    snapshot, current = source[-1], application.connection.serialize()
    viewSettings = application.connection.execute(
        "SELECT key, value FROM app_settings "
        "WHERE substr(key, 1, 5) = 'view_' OR key = 'open_project_tabs'").fetchall()
    try:
        application.connection.deserialize(snapshot)
        with application.connection:
            application.connection.execute(
                "DELETE FROM app_settings "
                "WHERE substr(key, 1, 5) = 'view_' OR key = 'open_project_tabs'")
            application.connection.executemany(
                "INSERT INTO app_settings (key, value) VALUES (?, ?)", viewSettings)
    except sqlite3.Error as error:
        try:
            application.connection.deserialize(current)
        except sqlite3.Error as restoreError:
            messagebox.showerror(
                f"{direction.title()} failed",
                f"{error}\nCannot restore the original database: {restoreError}",
                parent=application.window)
            return False
        messagebox.showerror(
            f"{direction.title()} failed", str(error),
            parent=application.window)
        return False
    source.pop()
    target.append(current)
    target[:] = target[-editHistoryLimit:]
    application.editCurrentSnapshot = application.connection.serialize()
    application.editHistoryChangeCount = application.connection.total_changes
    application.editViewChangeCount = 0
    reloadEditHistorySettings(application)
    application.refresh()
    updateEditHistoryMenu(application)
    return True


def undoEditHistory(application):
    return moveEditHistory(application, "undo")


def redoEditHistory(application):
    return moveEditHistory(application, "redo")
