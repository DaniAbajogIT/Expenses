import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from createResponsiveToolbar import createResponsiveToolbar
from findHeaders import findHeaders
from showImport import ImportView


class SheetView(ImportView):
    def __init__(self, parent, getConnection, onImport, dateDescending=True):
        super().__init__(parent, getConnection, onImport, "Import from Google Sheets", dateDescending=dateDescending)
        self.sheetId = None
        self.sheetFile = tk.StringVar(value="No sheet selected")
        self.sheetTab = tk.StringVar()
        self.headerRow = tk.StringVar(value="Auto")
        self.status.set("Select a .gsheet shortcut to begin.")

        controls = createResponsiveToolbar(self.frame)
        ttk.Button(controls, text="Select sheet...", command=self.selectSheet).pack(side="left")
        ttk.Label(controls, textvariable=self.sheetFile).pack(side="left", padx=8)
        fields = createResponsiveToolbar(self.frame, pady=(8, 0))
        tabField = ttk.Frame(fields)
        tabField.pack(side="left", padx=(0, 8))
        ttk.Label(tabField, text="Tab").pack(anchor="w")
        self.tabs = ttk.Combobox(tabField, textvariable=self.sheetTab, state="readonly", width=25)
        self.tabs.pack()
        self.tabs.bind("<<ComboboxSelected>>", self.changeTab)
        headerField = ttk.Frame(fields)
        headerField.pack(side="left", padx=(0, 8))
        ttk.Label(headerField, text="Header row").pack(anchor="w")
        ttk.Entry(headerField, textvariable=self.headerRow, width=10).pack()
        ttk.Button(fields, text="Read sheet", command=self.loadSheet).pack(side="left")
        self.createPreview()

    def getSource(self):
        return self.sheetId, self.sheetTab.get(), self.headerRow.get().strip()

    def selectSheet(self):
        path = filedialog.askopenfilename(
            parent=self.window, title="Select Google sheet",
            initialdir=str(Path.home()),
            filetypes=(("Google Sheets shortcut", "*.gsheet"),),
        )
        if not path: return
        self.loadedSource = None
        self.sheetId = None
        self.sheetFile.set(path)
        self.sheetTab.set("")
        self.tabs.configure(values=())
        self.status.set("Connecting to Google...")
        self.window.update_idletasks()
        try:
            from google.auth.exceptions import GoogleAuthError
            from requests.exceptions import RequestException
            from getSheetInfo import getSheetInfo
        except ModuleNotFoundError as error:
            messagebox.showerror("Missing dependencies", f"{error}\nInstall dependencies using the README and restart the application.", parent=self.window)
            self.status.set("Could not connect to Google.")
            return
        try:
            self.sheetId, tabs = getSheetInfo(path)
            self.tabs.configure(values=tabs)
            self.sheetTab.set(next((tab for tab in tabs if tab.casefold() == "banco"), tabs[0]))
            self.headerRow.set("Auto")
            self.loadSheet()
        except (GoogleAuthError, RequestException, OSError, ValueError) as error:
            self.status.set("Could not open the selected sheet.")
            messagebox.showerror("Google Sheets open failed", str(error), parent=self.window)

    def changeTab(self, event):
        self.headerRow.set("Auto")
        self.loadSheet()

    def loadSheet(self):
        self.loadedSource = None
        if not self.sheetId or not self.sheetTab.get():
            messagebox.showinfo("Select sheet", "Select a .gsheet shortcut first.", parent=self.window)
            return
        try:
            from google.auth.exceptions import GoogleAuthError
            from requests.exceptions import RequestException
            from readSheet import readSheet
        except ModuleNotFoundError as error:
            self.status.set("Could not read the sheet.")
            messagebox.showerror("Missing dependencies", f"{error}\nInstall dependencies using the README and restart the application.", parent=self.frame)
            return
        try:
            tab = self.sheetTab.get().replace("'", "''")
            rows = readSheet(self.sheetId, f"'{tab}'!A1:ZZ")
            if not rows: raise ValueError("The range contains no data.")
            headerIndex = findHeaders(rows, self.headerRow.get())
            self.showRows(rows, headerIndex)
            self.loadedSource = self.getSource()
            self.status.set(f"Read only · {len(self.rows)} rows · headers in row {headerIndex + 1} · {self.dateStatus()} · check the columns.")
        except (GoogleAuthError, RequestException, OSError, ValueError) as error:
            self.status.set("Could not read the sheet; the previous preview has not been updated.")
            messagebox.showerror("Google Sheets read failed", str(error), parent=self.frame)

