class DatabaseMergeViewManagedatabasemergesources:
    def changeParentDatabase(self, event=None):
        self.connection = self.databaseChoices[self.parentDatabase.get()]
        if hasattr(self, "childRows"): self.preview(self.childRows)

    def changeChildDatabase(self, event=None):
        name = self.childDatabase.get()
        if name == self.IMPORT_CLIPBOARD:
            self.openClipboardImport()
        elif name == self.SELECT_DATABASE:
            self.openCommon()
        elif name:
            self.setChildData(readDatabaseMergeData(self.databaseChoices[name]))

    def setChildData(self, data):
        self.childCategories = data["categories"]
        self.childAssignments = data["assignments"]
        self.childConcepts = data["concepts"]
        self.preview(data["movements"])

    def openClipboardImport(self, loadFile=False):
        if self.temporaryConnection is not None: self.temporaryConnection.close()
        self.temporaryConnection = openDatabase(":memory:")
        connection = self.temporaryConnection
        def imported():
            if connection is not self.temporaryConnection: return
            label = "Imported table"
            self.databaseChoices[label] = connection
            self.childPicker.configure(values=tuple(dict.fromkeys((
                *self.databaseChoices, self.IMPORT_CLIPBOARD,
                self.SELECT_DATABASE))))
            self.childDatabase.set(label)
            self.setChildData(readDatabaseMergeData(connection))
        self.temporaryImport = GenericView(
            self.window, lambda: connection, imported,
            title="Import new merge data")
        if loadFile:
            self.temporaryImport.window.after_idle(
                self.temporaryImport.loadTableFile)

    def openCommon(self):
        path = filedialog.askopenfilename(
            parent=self.window, title="Select child database",
            filetypes=(("SQLite database", "*.sqlite3 *.db"), ("All files", "*.*")))
        if not path: return
        try:
            data = loadDatabaseMergeData(path)
            label = Path(path).name
            self.childDatabase.set(label)
            self.setChildData(data)
        except (sqlite3.Error, OSError, ValueError) as error:
            messagebox.showerror("Cannot open child database", str(error),
                                 parent=self.window)

    def preview(self, common):
        self.childRows = list(common)
        current = list(getMovements(self.connection))
        childActions = list(mergeActions(current, self.childRows))
        categoryNames = {
            row[0] for row in self.connection.execute(
                "SELECT name FROM concepts")}
        parentAssignments = dict(self.connection.execute(
            "SELECT description, category FROM concept_categories"))
        try:
            reference = referenceIndex(
                loadCategoryReference(connection=self.connection))
        except (OSError, ValueError, UnicodeError) as error:
            messagebox.showerror(
                "Category reference failed",
                f"Cannot read the category reference: {error}",
                parent=self.window)
            reference = {}
        self.proposedCategories = {
            movement[0]: proposedMergeCategory(
                movement, self.childConcepts, self.childAssignments,
                parentAssignments, categoryNames, reference)
            for action, movement, _ in childActions
            if action == "Add from child"}
        self.actions = mergePreviewRows(
            current, childActions,
            dateDescending=self.dateDescending)
        for item in self.table.get_children(): self.table.delete(item)
        for index, (action, movement, reason) in enumerate(self.actions):
            identifier, movementDate, movementType, description, cents, _account = movement
            self.table.insert("", "end", iid=str(index), values=(
                "Yes" if action == "Add from child" else "No", action, movementDate,
                movementLabels.get(movementType, movementType),
                description, formatAmount(cents),
                self.proposedCategories.get(identifier, "")
                if action == "Add from child" else "",
                "Parent" if action == "Context" else "Child", reason),
                tags=("add",) if action == "Add from child" else
                ("already",) if action == "Already" else ())
        self.tableFilter.load()
        self.updatePlan()
