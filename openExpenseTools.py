import sqlite3
from pathlib import Path
from tkinter import filedialog, messagebox

from openExistingDatabase import openExistingDatabase


def finishToolEditors(application):
    return (application.finishCategoryEdit()
            and application.finishMovementCategoryEdit())


def openMovementDecompositionAction(
        application, viewClass, movementId=None, initialCategories=None,
        initialMonth=None, createNewDatabase=True,
        initialCategory=None, initialMovements=None,
        splitInCategories=False, splitInOtherSql=False):
    if (not application.finishCategoryEdit()
            or not application.saveCategory()
            or not application.finishMovementCategoryEdit()
            or not application.finishMovementConceptEdit(refresh=False)):
        return
    movementIds = list(initialMovements or (
        [movementId] if movementId is not None else []))
    for index, currentId in enumerate(movementIds):
        seed = application.connection.execute(
            "SELECT movementId FROM decomposition_created_movements "
            "WHERE createdMovementId = ?", (currentId,)).fetchone()
        if seed is not None: movementIds[index] = seed[0]
    movementIds = list(dict.fromkeys(movementIds))
    workspace = application.tabWorkspace
    choices = (
        workspace.orderedDatabaseChoices()
        if workspace is not None
        else [("(active database)", application.connection)])
    viewClass(
        application.window, application.connection, application.refresh,
        dateDescending=application.activeDateDescending,
        initialMovement=movementId, initialMovements=movementIds,
        databaseChoices=choices,
        onCreateDatabase=application.openSplitDatabase,
        initialCategories=initialCategories,
        initialMonth=initialMonth,
        createNewDatabase=createNewDatabase,
        initialCategory=initialCategory,
        splitInCategories=splitInCategories,
        splitInOtherSql=splitInOtherSql)


def openChartDecompositionAction(
        application, month, label, categories, mode="database"):
    expanded = set()
    for category in categories:
        expanded.update(
            name for name in application.categoryNames
            if application.categoryMerges.get(name, name) == category)
        if category is None or category not in application.categoryNames:
            expanded.add(category)
    application.openMovementDecomposition(
        initialCategories=expanded, initialMonth=month,
        createNewDatabase=False,
        initialCategory=(
            next(iter(expanded))
            if mode == "category" and len(expanded) == 1 else None),
        splitInCategories=mode == "categories",
        splitInOtherSql=mode == "database")


def openSplitDatabaseAction(application, path):
    workspace = application.tabWorkspace or getattr(
        application, "detachedOwner", None)
    connection = openExistingDatabase(path)
    if workspace is None:
        application.connection.close()
        application.connection = connection
        application.isTemporary = False
        application.updateDatabaseLabel()
        application.refresh()
        return
    workspace.addDatabaseTab(connection, Path(path))


def openDatabaseMergeAction(
        application, viewClass, initialSource=None, initialData=None):
    if not finishToolEditors(application): return
    workspace = application.tabWorkspace
    choices = (
        workspace.orderedDatabaseChoices()
        if workspace is not None
        else [("Active database", application.connection)])
    viewClass(
        application.window, application.connection, application.refresh,
        dateDescending=application.activeDateDescending,
        databaseChoices=choices,
        onCreateDatabase=application.openSplitDatabase,
        initialSource=initialSource,
        initialData=initialData)


def openCategoryComparisonAction(application, viewClass):
    if not finishToolEditors(application): return
    workspace = application.tabWorkspace
    choices = (
        workspace.orderedDatabaseChoices()
        if workspace is not None
        else [("Active database", application.connection)])
    viewClass(
        application.window, application.connection, application.refresh,
        databaseChoices=choices)


def openCategoryMappingsAction(application, viewClass):
    if not finishToolEditors(application): return
    workspace = application.tabWorkspace
    choices = (
        workspace.orderedDatabaseChoices()
        if workspace is not None
        else [("Active database", application.connection)])
    onChange = (
        application.refresh
        if workspace is None else workspace.refreshDatabaseApplications)
    viewClass(
        application.window, application.connection, onChange,
        databaseChoices=choices)


def exportMovementRowsAction(application, export):
    if not finishToolEditors(application): return
    path = filedialog.asksaveasfilename(
        parent=application.window, title="Export movements",
        defaultextension=".csv", initialfile="movements.csv",
        filetypes=(("CSV files", "*.csv"), ("All files", "*.*")))
    if not path: return
    try:
        count = export(application.connection, path)
    except (OSError, UnicodeError, sqlite3.Error) as error:
        messagebox.showerror(
            "Export movements failed", str(error),
            parent=application.window)
        return
    messagebox.showinfo(
        "Movements exported",
        f"Exported {count} movements to {Path(path).name}.",
        parent=application.window)


def openTransferPairsAction(application, viewClass):
    if not finishToolEditors(application): return
    workspace = application.tabWorkspace
    choices = (
        workspace.orderedDatabaseChoices()
        if workspace is not None
        else [("Active database", application.connection)])
    viewClass(
        application.window, application.connection, application.refresh,
        databaseChoices=choices)
