import sys
from pathlib import Path

runtimePath = Path(__file__).resolve().parent / "code" / "runtime"
if str(runtimePath) not in sys.path: sys.path.insert(0, str(runtimePath))
from sourceBootstrap import prepareSourcePaths

prepareSourcePaths()

if __name__ == "__main__":
    from useEnvironment import useEnvironment
    useEnvironment()

import json
import re
import sqlite3
import tkinter as tk
from calendar import monthrange
from datetime import date
from pathlib import Path
from tkinter import colorchooser, filedialog, font, messagebox, simpledialog, ttk

from buildExpenseInterface import (
    buildExpenseCategoryTable, buildExpenseCharts, buildExpenseConceptTable,
    buildExpenseMenu, buildDuplicateTable,
    buildMainMovementTable, buildMovementTabTables, bindMovementEditors,
    finishExpenseInterface, initializeExpenseApplicationState)
from acceptDuplicates import acceptDuplicates
from cardRefund import isCardRefund
from clearMovements import clearMovements
from deleteMovements import deleteMovements
from filterTable import setTableVisualization
from filterCategoryPopup import bindCategoryPopup
from formatAmount import formatAmount
from formatCountSummary import formatCountSummary
from exportMovements import exportMovements
from manageCategoryMappings import CategoryMappingsView
from findDuplicateGroups import findDuplicateGroups
from getAcceptedDuplicates import getAcceptedDuplicates
from getLastDatabase import getLastDatabase
from importCategoryColors import importCategoryColorsAction
from loadCategoryState import loadCategoryState
from manageCategoryActions import (
    addConceptNamesAction,
    clearCategoryMergeAction, deleteBudgetPeriodAction, deleteCategoryAction, parseBudgetDate, renameCategoryAction,
    saveBudgetPeriodAction, saveCategoryColorAction, suggestBudgetBetween, suggestBudgetStart,
    setCategoryMergeAction)
from manageMovementActions import (
    acceptDuplicatesAction, deleteOneMovementAction,
    moveMovementMonthAction, rejectDuplicatesAction,
    restoreMovementDateAction, saveBalanceAdjustmentAction,
    undoSplitMovementAction)
from movementItems import loadMovementItems
from manageEditHistory import (
    redoEditHistory, undoEditHistory)
from manageViewSettings import initializeViewSettings
from manageDatabaseFiles import (
    clearActiveDatabaseAction, clearAllDatabasesAction,
    clearProjectsAction, closeAction, closeFilesAction, confirmTemporaryAction,
    newFileAction, openFileAction, saveAllFilesAction, saveFileAction,
    saveFileAsAction)
from manageDatabaseTabs import (
    activateDatabaseTabAction, addDatabaseTabAction,
    closeAllDatabasesAction, closeContextDatabaseTabAction,
    closeDatabaseTabAction, closeDetachedDatabaseAction,
    detachDatabaseTabAction, dockDatabaseAction,
    dragDatabaseTabAction, finishDatabaseTabDragAction,
    finishDetachedTabDragAction, moveDetachedTabAction,
    orderedDatabaseChoicesAction, rememberTabsAction,
    rememberWindowAction, showDatabaseTabMenuAction,
    startDatabaseTabDragAction)
from openDatabase import openDatabase
from openExistingDatabase import openExistingDatabase
from openExpenseTools import (
    exportMovementRowsAction, finishToolEditors, openCategoryComparisonAction,
    openCategoryMappingsAction, openChartDecompositionAction,
    openDatabaseMergeAction, openMovementDecompositionAction,
    openSplitDatabaseAction, openTransferPairsAction)
from parseBankAmount import parseBankAmount
from prepareConceptAssignments import prepareConceptGroups
from refreshApplication import finishRefreshEditors, refreshApplicationAction
from renderApplication import (
    renderMovementTableAction, updateExpenseCategoriesAction, updateMovementTotalAction,
    updateMonthlyDetailAction, updateSummaryAction)
from rememberDatabase import getWindowGeometry, rememberDatabase
from rememberOpenDatabases import getOpenDatabases
from rejectDuplicates import rejectDuplicates
from configureToolWindow import configureToolWindow, scheduleToolWindowPlacement
from restoreWindowGeometry import restoreWindowGeometry
from saveDatabase import saveDatabase
from saveMovement import movementLabels, movementTypes, saveMovement
from showBankComparison import BankComparisonView
from showCategoryComparison import CategoryComparisonView
from showMovementDecomposition import MovementDecompositionView
from showIncomeCorrection import IncomeCorrectionView
from correctIncome import undoIncomeCorrectionAction
from showMovementItems import MovementItemsView, MovementProjectView
from showCategoryReference import CategoryReferenceView
from showDatabaseMerge import DatabaseMergeView
from showDateCalendar import showDateCalendar
from suggestBudgetName import suggestBudgetName
from showConceptRules import ConceptRulesView, cleanConceptMetadata, conceptWithoutReference, groupConcepts, normalizeConcept
from showGeneric import GenericView
from showTransferPairs import TransferPairsView
from showDuplicates import showDuplicateGroups
from showExpenseCategories import (
    expenseCategoryTotals, stableCategoryColor, updateMonthChecks)
from expenseApplication.manageApplicationFiles import ManageApplicationFilesMixin
from expenseApplication.manageApplicationDatabases import ManageApplicationDatabasesMixin
from showSheet import SheetView
from validateDate import validateDate
from bindClassMixins import bindClassMixins
from projectTickets.manageTableEditing import nextEditableCell, revealTableCell


from expenseApplication.navigateApplication import NavigateApplicationMixin
from expenseApplication.manageConceptEditing import ManageConceptEditingMixin
from expenseApplication.manageMovementEditing import ManageMovementEditingMixin
from expenseApplication.manageExpenseTools import ManageExpenseToolsMixin
from expenseApplication.manageExpenseCategories import ManageExpenseCategoriesMixin
from expenseApplication.manageExpenseSettings import ManageExpenseSettingsMixin
from expenseApplication.manageExpensePeriod import ManageExpensePeriodMixin


class Application(
        ManageApplicationFilesMixin, ManageApplicationDatabasesMixin,
        NavigateApplicationMixin, ManageConceptEditingMixin,
        ManageMovementEditingMixin, ManageExpenseToolsMixin,
        ManageExpenseCategoriesMixin, ManageExpenseSettingsMixin,
        ManageExpensePeriodMixin):
    def __init__(self, window, connection, workspace=None, multiDatabase=False):
        initializeExpenseApplicationState(
            self, window, connection, workspace, multiDatabase)
        buildExpenseMenu(self, window, workspace)
        buildExpenseCharts(self)
        buildMovementTabTables(self)
        buildMainMovementTable(self)
        buildDuplicateTable(self)
        bindMovementEditors(self)
        buildExpenseConceptTable(self)
        buildExpenseCategoryTable(self)
        self.restoringView = True
        finishExpenseInterface(self)
        self.defaultViewPeriod = (self.periodStart.get(), self.periodEnd.get(), self.periodMonths.get())
        initializeViewSettings(self)
        self.restoringView = False
        self.refresh()
        self.updateMonthlyDetail()

































bindClassMixins(Application, globals())


def start():
    from launchExpenseApplication import launchExpenseApplication
    return launchExpenseApplication(Application)


if __name__ == "__main__":
    start()
