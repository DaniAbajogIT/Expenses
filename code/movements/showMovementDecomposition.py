import sqlite3
import tkinter as tk
from decimal import Decimal, InvalidOperation
from datetime import date
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from createResponsiveToolbar import createResponsiveToolbar
from formatAmount import formatAmount
from getMovements import getMovements
from loadSplitDatabase import loadSplitDatabase
from openDatabase import openDatabase
from openExistingDatabase import openExistingDatabase
from parseBankAmount import parseBankAmount
from parseBankDate import parseBankDate
from prepareDatabaseSplit import childWithinDays, matchSplitMovements
from saveDatabase import saveDatabase
from configureToolWindow import configureToolWindow
from filterTable import TableFilter
from filterCategoryPopup import bindCategoryPopup
from showGeneric import GenericView
from showConceptRules import matchesConcept, normalizeConcept
from projectTickets.manageTableEditing import bindPopupReturn, nextEditableCell, revealTableCell


def compactAmount(cents):
    return (f"{cents // 100:,} €" if cents % 100 == 0
            else formatAmount(cents))


def weightedCents(cents, factor):
    return int(Decimal(abs(cents)) * Decimal(str(factor)))


def splitMovementDate(parentDate, childDate, keepParentDate):
    if keepParentDate: return parentDate
    try:
        parent = date.fromisoformat(parentDate)
        child = date.fromisoformat(childDate)
    except ValueError:
        return parentDate
    parentMonth = parent.year * 12 + parent.month - 1
    childMonth = child.year * 12 + child.month - 1
    return (childDate
            if 0 <= childMonth - parentMonth <= 1
            else parentDate)


def undoMovementSplit(connection, movementId):
    seed = connection.execute(
        "SELECT date, type, description, cents, account, "
        "duplicateAccepted, originalConcept "
        "FROM decomposition_original_movements WHERE movementId = ?",
        (movementId,)).fetchone()
    if seed is None: return False
    connection.execute(
        "DELETE FROM decomposition_child_sources WHERE createdMovementId IN "
        "(SELECT createdMovementId FROM decomposition_created_movements "
        "WHERE movementId = ?)", (movementId,))
    connection.execute(
        "DELETE FROM movements WHERE id IN "
        "(SELECT createdMovementId FROM decomposition_created_movements "
        "WHERE movementId = ?)", (movementId,))
    connection.execute(
        "INSERT INTO movements "
        "(id, date, type, description, cents, account, duplicateAccepted) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)", (movementId, *seed[:-1]))
    if not seed[-1] or seed[-1] == seed[2]:
        connection.execute(
            "DELETE FROM movement_concepts WHERE movementId = ?",
            (movementId,))
    else:
        connection.execute(
            "INSERT INTO movement_concepts (movementId, concept) VALUES (?, ?) "
            "ON CONFLICT(movementId) DO UPDATE SET concept = excluded.concept",
            (movementId, seed[-1]))
    connection.execute(
        "DELETE FROM decomposition_created_movements WHERE movementId = ?",
        (movementId,))
    connection.execute(
        "DELETE FROM decomposition_original_movements WHERE movementId = ?",
        (movementId,))
    return True


from bindClassMixins import bindClassMixins
from splitDatabase.buildSplitView import BuildSplitViewMixin
from splitDatabase.loadSplitSources import LoadSplitSourcesMixin
from splitDatabase.editSplitDetails import EditSplitDetailsMixin
from splitDatabase.calculateSplit import CalculateSplitMixin
from splitDatabase.saveSplit import SaveSplitMixin
class MovementDecompositionView(BuildSplitViewMixin, LoadSplitSourcesMixin, EditSplitDetailsMixin, CalculateSplitMixin, SaveSplitMixin):
    MANUAL_SPLIT = "Manual split only"
    CATEGORY_SPLIT = "Categories..."
    CATEGORY_EXPENSE_MONTH = "Category Expense Month..."
    IMPORT_CLIPBOARD = "Import new..."
    SELECT_DATABASE = "Select database..."

bindClassMixins(MovementDecompositionView, globals())
