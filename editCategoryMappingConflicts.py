class EditCategoryMappingConflictsMixin:
    def editConflict(self, event):
        if self.conflictTable.identify_region(event.x, event.y) != "cell":
            return
        item = self.conflictTable.identify_row(event.y)
        column = self.conflictTable.column(
            self.conflictTable.identify_column(event.x), "id")
        if not item or column == "concept": return
        return self.openConflictEdit(item, column)

    def openConflictEdit(self, item, column):
        bounds = self.conflictTable.bbox(item, column)
        index = int(column.removeprefix("source"))
        if not bounds or index >= len(self.databaseChoices): return
        database, connection = self.databaseChoices[index]
        concept = self.conflictTable.set(item, "concept")
        if not self.conflictTable.set(item, column): return
        categories = {
            name for _, candidate in self.databaseChoices
            for name, in candidate.execute(
                "SELECT name FROM concepts ORDER BY name")}
        categories.update(
            category for _, _, category in self.conflicts)
        self.conflictEditorValues = tuple(sorted(
            categories, key=lambda value: (
                value.casefold(), value)))
        self.conflictEditor.configure(
            values=self.conflictEditorValues)
        currentCategories = sorted({
            category
            for sourceDatabase, sourceConcept, category in self.conflicts
            if sourceDatabase == database
            and normalizeConcept(sourceConcept) == normalizeConcept(concept)
        }, key=lambda value: value.casefold())
        initial = (
            currentCategories[0]
            if currentCategories
            else self.conflictTable.set(item, column))
        self.conflictEditor.set(initial)
        if initial in self.conflictEditorValues:
            self.conflictEditor.current(
                self.conflictEditorValues.index(initial))
        self.conflictEditSession = (
            item, column, database, connection, concept)
        x, y, width, height = bounds
        self.conflictEditor.place(
            x=x, y=y, width=width, height=height)
        self.conflictEditor.focus_set()
        self.conflictEditor.selection_range(0, "end")
        self.conflictEditor.after_idle(self.postConflictEditor)
        return "break"

    def postConflictEditor(self):
        if self.conflictEditSession is None: return
        try:
            self.conflictEditor.tk.call(
                "ttk::combobox::Post", self.conflictEditor)
        except tk.TclError:
            pass

    def saveConflictEdit(self, event=None):
        if self.conflictEditSession is None: return
        item, column, database, connection, concept = (
            self.conflictEditSession)
        category = self.conflictEditor.get().strip()
        if " / " in category and category not in self.conflictEditorValues:
            messagebox.showerror(
                "Choose one category",
                "Choose one category from the popup; the combined "
                "A / B display is not a valid category.",
                parent=self.window)
            self.conflictEditor.focus_set()
            return False
        if not normalizeConcept(category):
            messagebox.showerror(
                "Invalid category",
                "Enter a category containing letters or numbers.",
                parent=self.window)
            self.conflictEditor.focus_set()
            return False
        known = next((
            value for value in self.conflictEditorValues
            if normalizeConcept(value) == normalizeConcept(category)),
            None)
        if known is not None:
            category = known
        else:
            messagebox.showerror(
                "Choose existing category",
                "Choose a category from the existing category list.",
                parent=self.window)
            self.conflictEditor.focus_set()
            return False
        concepts = {
            sourceConcept
            for sourceDatabase, sourceConcept, _ in self.conflicts
            if sourceDatabase == database
            and normalizeConcept(sourceConcept) == normalizeConcept(concept)}
        try:
            applyCategoryMappings(
                connection, [(value, category) for value in concepts])
        except (sqlite3.Error, ValueError) as error:
            messagebox.showerror(
                "Resolve conflict failed", str(error),
                parent=self.window)
            self.conflictEditor.focus_set()
            return False
        self.conflictEditSession = None
        self.conflictEditor.place_forget()
        self.mappingChangesPending = True
        self.loadDatabaseMappings()
        return "break"

    def moveConflictEdit(self, event=None):
        if self.conflictEditSession is None: return "break"
        item, column, _, _, _ = self.conflictEditSession
        table = self.conflictTable
        display = table["displaycolumns"]
        count = len(table["columns"]) if display == ("#all",) else len(display)
        columns = [table.column(f"#{index}", "id") for index in range(1, count + 1)]
        cells = [
            (normalizeConcept(table.set(row, "concept")), name)
            for row in table.get_children() for name in columns
            if name.startswith("source") and table.set(row, name)]
        current = (normalizeConcept(table.set(item, "concept")), column)
        if current not in cells or not self.saveConflictEdit(): return "break"
        for concept, name in cells[cells.index(current) + 1:]:
            row = next((
                candidate for candidate in table.get_children()
                if normalizeConcept(table.set(candidate, "concept")) == concept
                and table.set(candidate, name)), None)
            if row is not None and revealTableCell(table, row, name):
                self.openConflictEdit(row, name)
                break
        return "break"

    def cancelConflictEdit(self, event=None):
        self.conflictEditSession = None
        self.conflictEditor.place_forget()
        return "break"
