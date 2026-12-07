import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk

from detectTable import detectColumns
from filterTable import TableFilter, sizeColumnsToContents
from configureToolWindow import configureToolWindow
from createResponsiveToolbar import createResponsiveToolbar
from findHeaders import columnNames
from formatAmount import formatAmount
from importMovements import importMovements
from parseBankAmount import parseBankAmount
from parseBankDate import parseBankDate
from parseMovement import findZeroType, parseMovement
from showInvalidRow import showInvalidRow

from prepareImportPreview import ImportViewPrepareimportpreview
from saveImportSelection import ImportViewSaveimportselection

class ImportView(ImportViewPrepareimportpreview, ImportViewSaveimportselection):
    def __init__(self, parent, getConnection, onImport, title, withTabs=False, dateDescending=True):
        self.window = tk.Toplevel(parent)
        configureToolWindow(self.window, title, "1100x700")
        self.window.transient(parent)
        self.window.grab_set()
        self.getConnection = getConnection
        self.onImport = onImport
        self.dateDescending = dateDescending
        self.rows = []
        self.rowNumbers = []
        self.loadedSource = None
        self.sortedDateColumn = None
        if withTabs:
            self.notebook = ttk.Notebook(self.window)
            self.notebook.pack(fill="both", expand=True)
            self.frame = ttk.Frame(self.notebook, padding=8)
            self.notebook.add(self.frame, text="Bank table")
        else:
            self.frame = ttk.Frame(self.window, padding=8)
            self.frame.pack(fill="both", expand=True)
        self.status = tk.StringVar()

from bindClassMixins import bindClassMixins
bindClassMixins(ImportView, globals())
