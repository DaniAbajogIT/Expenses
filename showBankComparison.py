import sqlite3
import tkinter as tk
from datetime import date, timedelta
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from compareBank import ambiguousBankChanges, applyBankChanges, compareBank, compareSnapshot, comparisonTotals, projectBankChanges
from configureToolWindow import configureToolWindow
from createResponsiveToolbar import createResponsiveToolbar
from filterTable import TableFilter, sizeColumnsToContents, stripeRows
from formatAmount import formatAmount
from getMovements import getMovements
from openExistingDatabase import openExistingDatabase
from openDatabase import openDatabase
from parseBankDate import parseBankDate
from parseMovement import findZeroType, parseMovement
from saveMovement import movementLabels
from showGeneric import GenericView


from manageBankComparisonActions1 import BankComparisonViewActions1Mixin
from manageBankComparisonActions2 import BankComparisonViewActions2Mixin
from manageBankComparisonActions3 import BankComparisonViewActions3Mixin
from manageBankComparisonActions4 import BankComparisonViewActions4Mixin

class BankComparisonView(BankComparisonViewActions1Mixin, BankComparisonViewActions2Mixin, BankComparisonViewActions3Mixin, BankComparisonViewActions4Mixin, GenericView):
    IMPORT_CLIPBOARD = "Import new..."
    SELECT_DATABASE = "Select database..."
