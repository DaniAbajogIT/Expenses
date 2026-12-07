class LoadSplitSourcesMixinManagesplitchildsources:
    def selectSavedChildDatabase(self):
        path = filedialog.askopenfilename(
            parent=self.window, title="Select saved child database",
            filetypes=(("SQLite database", "*.sqlite3 *.db"), ("All files", "*.*")))
        if not path:
            self.childDatabase.set(self.MANUAL_SPLIT)
            return
        try:
            rows, self.childFileCategories = loadSplitDatabase(path)
            self.childFilePath = str(Path(path).resolve()).casefold()
            self.childFileRows = sorted(
                rows, key=lambda row: (row[1], row[0]))
            self.childFileLabel = Path(path).name
            values = (
                *self.databaseChoices, self.childFileLabel,
                self.MANUAL_SPLIT, self.IMPORT_CLIPBOARD,
                self.SELECT_DATABASE)
            self.childPicker.configure(values=tuple(dict.fromkeys(values)))
            self.childDatabase.set(self.childFileLabel)
            self.removedDetailKeys.clear()
            self.refreshChildPreview()
        except (sqlite3.Error, OSError, ValueError) as error:
            messagebox.showerror("Cannot open child database", str(error),
                                 parent=self.window)

    def openClipboardImport(self):
        if self.temporaryConnection is not None:
            self.temporaryConnection.close()
        self.temporaryConnection = openDatabase(":memory:")
        connection = self.temporaryConnection
        def imported():
            if connection is not self.temporaryConnection: return
            label = "Imported child"
            self.databaseChoices[label] = connection
            self.childPicker.configure(values=tuple(dict.fromkeys((
                *self.databaseChoices, self.MANUAL_SPLIT,
                self.IMPORT_CLIPBOARD, self.SELECT_DATABASE))))
            self.childDatabase.set(label)
            self.changeChildDatabase()
        self.temporaryImport = GenericView(
            self.window, lambda: connection, imported,
            title="Import new child database")

    def refreshChildPreview(self):
        childName = self.childDatabase.get()
        if childName == self.MANUAL_SPLIT or (
                childName in self.databaseChoices
                and self.databaseChoices[childName] is self.connection):
            self.childCategories = {}
            self.detailRows = []
            self.previewCandidates.clear()
            self.assignments.clear()
            self.included.clear()
            self.factors.clear()
            self.recalculate()
            return
        rows = (self.childFileRows if childName == self.childFileLabel else
                getMovements(self.databaseChoices[childName]))
        childConnection = (None if childName == self.childFileLabel else
                           self.databaseChoices[childName])
        self.childCategories = (
            self.childFileCategories if childName == self.childFileLabel else
            dict(childConnection.execute(
                "SELECT description, category FROM concept_categories"))
            if childConnection is not None else {})
        rows = [row for row in rows
                if row[2].casefold() in ("gasto", "expense")]
        self.preview(sorted(rows, key=lambda row: (row[1], row[0])))

    def readKeepParentDate(self):
        row = self.connection.execute(
            "SELECT value FROM app_settings "
            "WHERE key = 'split_keep_parent_date'").fetchone()
        return row is None or row[0] == "1"

    def saveKeepParentDate(self):
        with self.connection:
            self.connection.execute(
                "INSERT INTO app_settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                ("split_keep_parent_date",
                 "1" if self.keepParentDate.get() else "0"))
