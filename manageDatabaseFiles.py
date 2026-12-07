import sqlite3
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

from clearProjectData import clearProjectData
from manageEditHistory import initializeEditHistory
from rememberDatabase import settingsPath
from rememberOpenDatabases import rememberOpenDatabases
from showMonthlySummary import SUMMARY_COLORS
from bindModuleFunctions import bindModuleFunctions

from manageDatabaseClearActions import (
    newFileAction,
    clearAllDatabasesAction,
    clearActiveDatabaseAction,
    clearProjectsAction)

from manageDatabaseOpenActions import (
    openFileAction,
    openDatabaseInWorkspace,
    closeFilesAction)

from manageDatabaseSaveActions import (
    saveFileAction,
    saveAllFilesAction,
    saveFileAsAction,
    confirmTemporaryAction,
    closeAction)

def activateDatabase(application, connection, temporary):
    application.connection.close()
    application.connection = connection
    for frame, _ in getattr(
            application, "projectMaterialTabs", {}).values():
        application.tabs.forget(frame)
        frame.destroy()
    for chart, _ in getattr(
            application, "projectChartTabs", {}).values():
        application.monthlyTabs.forget(chart)
        chart.destroy()
    if hasattr(application, "projectMaterialTabs"):
        application.projectMaterialTabs.clear()
    if hasattr(application, "projectChartTabs"):
        application.projectChartTabs.clear()
    if hasattr(application, "projectBudgets"):
        application.projectBudgets.connection = connection
    if hasattr(application, "productsView"):
        application.productsView.connection = connection
    if hasattr(application, "ticketsView"):
        application.ticketsView.connection = connection
    if hasattr(application, "suppliersView"):
        application.suppliersView.connection = connection
    if hasattr(application, "projectChart"):
        application.projectChart.connection = connection
    for chart in getattr(application, "catalogCharts", {}).values():
        chart.connection = connection
    application.isTemporary = temporary
    application.loadTableVisualization()
    application.loadDisabledLegendFilters()
    application.loadRefundSetting()
    application.loadMonthStartSetting()
    application.applyGeneralFontSize()
    application.expenseChartLabels = application.readJsonSetting("expense_chart_labels", {})
    application.expenseCategoryChart.setBarLabels(application.expenseChartLabels)
    application.monthlyChart.legendColors = dict(SUMMARY_COLORS)
    application.monthlyChart.setLegendColors(dict(connection.execute(
        "SELECT substr(key, 15), value FROM app_settings WHERE key LIKE 'general_color_%'")))
    application.viewSettings.load()
    initializeEditHistory(application)
    application.updateDatabaseLabel()
    application.refresh()
    application.updateMonthlyDetail()
    application.temporaryChangeBaseline = (
        application.connection.total_changes)


bindModuleFunctions(globals(), (
    "newFileAction", "clearAllDatabasesAction",
    "clearActiveDatabaseAction", "clearProjectsAction",
    "openFileAction", "openDatabaseInWorkspace", "closeFilesAction",
    "saveFileAction", "saveAllFilesAction", "saveFileAsAction",
    "confirmTemporaryAction", "closeAction"))
























