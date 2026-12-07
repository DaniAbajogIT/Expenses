import sqlite3
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from categoryReference import loadCategoryReference, referenceIndex
from formatAmount import formatAmount
from getMovements import getMovements
from mergeDatabaseData import (
    applyDatabaseMerge, loadDatabaseMergeData, mergeActions,
    mergePreviewRows, proposedMergeCategory, readDatabaseMergeData)
from openDatabase import openDatabase
from openExistingDatabase import openExistingDatabase
from saveMovement import movementLabels
from saveDatabase import saveDatabase
from configureToolWindow import configureToolWindow
from createResponsiveToolbar import createResponsiveToolbar
from showGeneric import GenericView
from filterTable import TableFilter

from buildDatabaseMergeView import DatabaseMergeViewBuilddatabasemergeview
from manageDatabaseMergeSources import DatabaseMergeViewManagedatabasemergesources
from applyDatabaseMergePlan import DatabaseMergeViewApplydatabasemergeplan

class DatabaseMergeView(DatabaseMergeViewBuilddatabasemergeview, DatabaseMergeViewManagedatabasemergesources, DatabaseMergeViewApplydatabasemergeplan):
    SELECT_DATABASE = "Select database..."
    IMPORT_CLIPBOARD = "Import new..."
    def __init__(
            self, parent, connection, onChange, databaseChoices=None,
            onCreateDatabase=None, initialSource=None, dateDescending=False,
            initialData=None):
        frame, controls, actionBar = self.initializeMergeView(
            parent, connection, onChange, databaseChoices,
            onCreateDatabase, initialSource, dateDescending)
        childNames = self.buildMergeControls(controls, connection)
        self.buildMergeTable(frame, actionBar)
        self.finishMergeView(
            frame, initialSource, initialData, childNames)

from bindClassMixins import bindClassMixins
bindClassMixins(DatabaseMergeView, globals())
