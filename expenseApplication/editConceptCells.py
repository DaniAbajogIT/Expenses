class EditConceptCellsMixin:
    def editCategory(self, event):
        if self.conceptsTable.identify_region(event.x, event.y) != "cell": return
        column = self.conceptsTable.identify_column(event.x)
        self.conceptCopyColumn = self.conceptsTable.column(column, "id")
        if self.conceptCopyColumn != "category": return
        item = self.conceptsTable.identify_row(event.y)
        if not item: return "break"
        self.openConceptCategory(item)
        return "break"

    def openConceptCategory(self, item):
        if not self.finishCategoryEdit(): return "break"
        selection = list(self.conceptsTable.selection())
        if item in selection and len(selection) > 1:
            self.conceptEditSelection = selection
        else:
            if selection: self.conceptsTable.selection_remove(*selection)
            self.conceptsTable.selection_set(item)
            self.conceptEditSelection = [item]
        self.conceptSelected = self.conceptsTable.set(item, "description")
        categories = {self.conceptsTable.set(selected, "category")
                      for selected in self.conceptEditSelection}
        initial = next(iter(categories)) if len(categories) == 1 else "<Multiple>"
        self.conceptInitialValue = initial
        self.categoryValue.set(initial)
        bounds = self.conceptsTable.bbox(item, "category")
        if bounds:
            x, y, width, height = bounds
            self.categoryEntry.configure(values=("", *self.categoryNames))
            self.categoryEntry.place(x=x, y=y, width=width, height=height)
            self.categoryEntry.focus_set()
            self.categoryEntry.selection_range(0, "end")
            self.categoryEntry.after_idle(self.postNextCategoryEditor)
        return "break"

    def editConceptText(self, event):
        if self.conceptsTable.identify_region(event.x, event.y) != "cell": return
        if self.conceptsTable.column(self.conceptsTable.identify_column(event.x), "id") != "description": return
        item = self.conceptsTable.identify_row(event.y)
        if not item: return "break"
        self.openConceptText(item)
        return "break"

    def openConceptText(self, item):
        if not self.finishCategoryEdit() or not self.finishMovementCategoryEdit(): return "break"
        current = self.conceptsTable.set(item, "description")
        editable = cleanConceptMetadata(current)
        self.conceptTextEdit = (
            item, current, set(self.conceptMovementIds[current]),
            self.connection)
        self.conceptTextEditor.delete(0, "end")
        self.conceptTextEditor.insert(0, editable)
        x, y, width, height = self.conceptsTable.bbox(item, "description")
        self.conceptTextEditor.place(x=x, y=y, width=width, height=height)
        self.conceptTextEditor.focus_set()
        self.conceptTextEditor.selection_range(0, "end")
        return "break"

    def moveConceptEdit(self, column):
        table = self.conceptsTable
        rows = table.get_children()
        if column == "description":
            if self.conceptTextEdit is None: return "break"
            item, _, movementIds, _ = self.conceptTextEdit
            originalItem = item
            if not self.finishConceptTextEdit(): return "break"
            item = next((
                self.conceptItems[name] for name, identifiers in self.conceptMovementIds.items()
                if movementIds.intersection(identifiers) and self.conceptItems.get(name) in table.get_children()), item)
        else:
            selected = self.conceptEditSelection or list(table.selection())
            if not selected: return "break"
            item = selected[0]
            originalItem = item
            if not self.finishCategoryEdit(): return "break"
        target = nextEditableCell(
            table, item, column, ("category",), rows, originalItem)
        if target and revealTableCell(table, *target): self.openConceptCategory(target[0])
        return "break"

    def finishConceptTextEdit(self, event=None, refresh=True):
        if self.conceptTextEdit is None: return True
        _, old, movementIds, connection = self.conceptTextEdit
        if connection is not self.connection:
            self.cancelConceptTextEdit()
            return True

        value = cleanConceptMetadata(self.conceptTextEditor.get())
        movements = connection.execute(
            "SELECT id, description FROM movements "
            f"WHERE id IN ({','.join('?' for _ in movementIds)})",
            tuple(movementIds)).fetchall()
        previousCategories = {
            self.movementCategory(movementId, description)
            for movementId, description in movements}
        try:
            with connection:
                connection.execute(
                    "DELETE FROM movement_concepts WHERE movementId IN "
                    f"({','.join('?' for _ in movementIds)})",
                    tuple(movementIds))
                if value:
                    connection.executemany(
                        "INSERT OR REPLACE INTO movement_concepts (movementId, concept) "
                        "VALUES (?, ?)",
                        ((movementId, value)
                         for movementId, original in movements
                         if normalizeConcept(original) != normalizeConcept(value)))
                    if len(previousCategories) == 1:
                        connection.execute(
                            "INSERT INTO concept_categories "
                            "(description, category) VALUES (?, ?) "
                            "ON CONFLICT(description) DO UPDATE "
                            "SET category = excluded.category "
                            "WHERE concept_categories.category = ''",
                            (value, next(iter(previousCategories))))
        except sqlite3.Error as error:
            messagebox.showerror("Concept failed", f"Cannot save concept: {error}", parent=self.window)
            return False
        self.conceptTextEditor.place_forget()
        self.conceptTextEdit = None
        if refresh: self.refresh()
        return True

    def cancelConceptTextEdit(self, event=None):
        self.conceptTextEditor.place_forget()
        self.conceptTextEdit = None
        return "break"

    def movementCategory(self, identifier, original):
        concept = self.movementConcepts.get(identifier, original)
        return self.categoryForConcept(concept)

    def categoryReportMovements(self, movements):
        return [
            (identifier, movementDate, movementType,
             self.movementConcepts.get(identifier, description),
             cents, account)
            for identifier, movementDate, movementType,
            description, cents, account in movements]
