import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from configureToolWindow import configureToolWindow
from openDatabase import openDatabase
from rememberDatabase import rememberWindowGeometry
from rememberOpenDatabases import rememberOpenDatabases

from manageDatabaseTabNavigation import addDatabaseTabAction, activateDatabaseTabAction, startDatabaseTabDragAction, dragDatabaseTabAction, finishDatabaseTabDragAction, orderedDatabaseChoicesAction, showDatabaseTabMenuAction, closeContextDatabaseTabAction
from manageDatabaseTabWindows import detachDatabaseTabAction, moveDetachedTabAction, finishDetachedTabDragAction, dockDatabaseAction, closeDetachedDatabaseAction, closeDatabaseTabAction, closeAllDatabasesAction, rememberWindowAction, rememberTabsAction
from bindModuleFunctions import bindModuleFunctions
bindModuleFunctions(globals(), ['addDatabaseTabAction', 'activateDatabaseTabAction', 'startDatabaseTabDragAction', 'dragDatabaseTabAction', 'finishDatabaseTabDragAction', 'orderedDatabaseChoicesAction', 'showDatabaseTabMenuAction', 'closeContextDatabaseTabAction', 'detachDatabaseTabAction', 'moveDetachedTabAction', 'finishDetachedTabDragAction', 'dockDatabaseAction', 'closeDetachedDatabaseAction', 'closeDatabaseTabAction', 'closeAllDatabasesAction', 'rememberWindowAction', 'rememberTabsAction'])
