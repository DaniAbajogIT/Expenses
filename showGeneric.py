import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from detectTable import detectHeaders
from loadTableFileData import loadTableData
from parsePastedTable import parsePastedTable
from showImport import ImportView


class GenericView(ImportView):
    def __init__(self, parent, getConnection, onImport, title="Import table", withTabs=False, dateDescending=True):
        super().__init__(parent, getConnection, onImport, title, withTabs, dateDescending)
        controls = ttk.LabelFrame(self.frame, text="Paste your table here", padding=8)
        controls.pack(fill="x")
        buttons = ttk.Frame(controls)
        buttons.pack(fill="x", pady=(0, 6))
        ttk.Button(
            buttons, text="Load file...",
            command=self.loadTableFile).pack(side="left")
        ttk.Button(buttons, text="Clear", command=self.clearTable).pack(side="left", padx=(8, 0))
        self.hasHeaders = tk.BooleanVar(value=True)
        self.prepareAfter = None
        ttk.Checkbutton(buttons, text="Table has headers", variable=self.hasHeaders).pack(side="left", padx=12)
        self.text = tk.Text(controls, height=6, wrap="none")
        self.text.pack(fill="x", expand=True)
        self.text.bind(
            "<<Paste>>",
            lambda event: self.schedulePrepareTable(),
            add="+")
        self.text.bind("<Destroy>", self.cancelPrepareTable, add="+")
        self.headerChoiceSource = None
        self.settingHeadersAutomatically = False
        self.hasHeaders.trace_add("write", self.headersChanged)
        self.status.set("Paste a table or load a file to prepare it.")
        self.createPreview()

    def loadTableFile(self):
        try:
            path = filedialog.askopenfilename(
                parent=self.window, title="Load table file",
                filetypes=(
                    ("Table files", "*.csv *.tsv *.txt *.xlsx"),
                    ("Excel workbook", "*.xlsx"),
                    ("All files", "*.*")))
        except tk.TclError as error:
            messagebox.showerror(
                "Load file failed",
                f"Cannot open the file picker: {error}",
                parent=self.window)
            return
        if not path: return
        try:
            text = loadTableData(path)
        except (OSError, UnicodeError, ValueError) as error:
            messagebox.showerror(
                "Load file failed", str(error), parent=self.window)
            return
        self.text.delete("1.0", "end")
        self.text.insert("1.0", text)
        self.loadedSource = None
        self.detectPastedHeaders()
        self.prepareTable()
        self.text.focus_set()

    def clearTable(self):
        self.loadedSource = None
        self.rows = []
        self.rowNumbers = []
        self.tableFilter.clear()
        self.table.configure(displaycolumns="#all")
        self.table.configure(columns=())
        self.tableFilter.sortColumn = None
        self.tableFilter.descending = False
        self.tableFilter.columnFilters.clear()
        self.tableFilter.text.set("")
        for field in self.fields.values():
            field.set("")
            field.configure(values=())
        self.text.delete("1.0", "end")
        self.hasHeaders.set(True)
        self.headerChoiceSource = None
        self.status.set("Paste a table or load a file to prepare it.")
        self.text.focus_set()

    def getSource(self):
        return self.text.get("1.0", "end-1c"), self.hasHeaders.get()

    def headersChanged(self, *args):
        if self.settingHeadersAutomatically: return
        self.headerChoiceSource = self.text.get("1.0", "end-1c")
        if self.headerChoiceSource.strip():
            self.schedulePrepareTable()

    def schedulePrepareTable(self):
        self.cancelPrepareTable()
        self.prepareAfter = self.text.after_idle(
            self.runPrepareTable)

    def runPrepareTable(self):
        self.prepareAfter = None
        if self.window.winfo_exists():
            self.prepareTable()

    def cancelPrepareTable(self, event=None):
        if self.prepareAfter is None: return
        try: self.text.after_cancel(self.prepareAfter)
        except tk.TclError: pass
        self.prepareAfter = None

    def setDetectedHeaders(self, text, rows, headerIndex):
        if self.headerChoiceSource == text: return
        detected = detectHeaders(rows, headerIndex)
        if detected is None: return
        self.settingHeadersAutomatically = True
        try:
            self.hasHeaders.set(detected)
        finally:
            self.settingHeadersAutomatically = False

    def detectPastedHeaders(self):
        text = self.text.get("1.0", "end-1c")
        try:
            rows = parsePastedTable(text)
        except ValueError:
            self.status.set(
                "Could not detect headers yet; check the table.")
            return
        headerIndex = next((index for index, row in enumerate(rows) if any(cell.strip() for cell in row)), 0)
        self.setDetectedHeaders(text, rows, headerIndex)

    def prepareTable(self):
        self.loadedSource = None
        try:
            text = self.text.get("1.0", "end-1c")
            rows = parsePastedTable(text)
            headerIndex = next((index for index, row in enumerate(rows) if any(cell.strip() for cell in row)), 0)
            self.setDetectedHeaders(text, rows, headerIndex)
            hasHeaders = self.hasHeaders.get()
            self.showRows(rows, headerIndex, hasHeaders)
            self.loadedSource = self.getSource()
            self.status.set(f"{len(self.rows)} rows · {'headers in row ' + str(headerIndex + 1) if hasHeaders else 'no headers'} · {self.dateStatus()} · check the columns.")
        except ValueError as error:
            self.status.set("Could not prepare the table.")
            messagebox.showerror("Invalid table", str(error), parent=self.window)
