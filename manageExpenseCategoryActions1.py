


class ManageExpenseCategoriesMixinActions1Mixin:
    def saveCategory(self, event=None):
        description = self.conceptSelected
        if description is None or self.conceptConnection is not self.connection: return True
        category = self.categoryValue.get().strip()
        if category == "<Multiple>": return True
        if category == self.conceptInitialValue:
            self.categoryValue.set(category)
            return True
        if category and not normalizeConcept(category):
            messagebox.showerror("Invalid category", "Enter a category containing letters or numbers.", parent=self.window)
            return False
        descriptions = [self.conceptsTable.set(item, "description")
                        for item in self.conceptEditSelection] or [description]
        members = set().union(*(self.conceptMembers[name] for name in descriptions))
        custom = any(
            name in set(self.movementConcepts.values())
            for name in descriptions)
        if not self.applyCategoryAssignments(
                members, category, descriptions if custom else members):
            return False
        self.conceptInitialValue = category
        self.categoryValue.set(category)
        return True

    def applyCategoryAssignments(
            self, members, category, assignmentKeys=None):
        members = set(members)
        assignmentKeys = set(assignmentKeys or members)
        try:
            with self.connection:
                if category:
                    self.connection.execute("INSERT OR IGNORE INTO concepts (name) VALUES (?)", (category,))
                self.connection.executemany(
                    "INSERT INTO concept_categories "
                    "(description, category) VALUES (?, ?) "
                    "ON CONFLICT(description) DO UPDATE "
                    "SET category = excluded.category",
                    ((member, category) for member in assignmentKeys))
        except sqlite3.Error as error:
            messagebox.showerror("Category failed", str(error), parent=self.window)
            return False
        for member in assignmentKeys: self.categories[member] = category
        self.loadAvailableConcepts()
        memberSet = members
        for description, group in self.conceptMembers.items():
            if memberSet.intersection(group):
                self.conceptsTable.set(self.conceptItems[description], "category", self.groupCategory(description))
        if self.conceptSelected is not None:
            self.conceptInitialValue = self.groupCategory(self.conceptSelected)
            self.categoryValue.set(self.conceptInitialValue)
        for table, tableFilter in (
                (self.table, self.tableFilter),
                (self.duplicatesTable, self.duplicatesTable.tableFilter)):
            for item in tableFilter.items:
                identifier, _ = self.movementItem(item)
                original = self.movementOriginals.get(identifier)
                if original is not None:
                    table.set(
                        item, "category",
                        self.movementCategory(identifier, original))
            tableFilter.apply(notify=False)
        self.conceptsFilter.apply(notify=False)
        self.updateExpenseCategories()
        self.updateSummary()
        self.updateConceptCount()
        return True

    def copyText(self, text):
        try:
            self.window.clipboard_clear()
            self.window.clipboard_append(text)
        except tk.TclError as error:
            messagebox.showerror("Copy failed", str(error), parent=self.window)

    def clipboardText(self):
        try:
            return self.window.clipboard_get()
        except tk.TclError as error:
            messagebox.showerror("Paste failed", str(error), parent=self.window)
            return None

    def copyConcept(self, event=None):
        selected = self.conceptsTable.selection()
        if selected: self.copyText(self.conceptsTable.set(selected[0], self.conceptCopyColumn))
        else: messagebox.showinfo("Copy concept", "Select a concept first.", parent=self.window)
        return "break"

    def copyConceptCategory(self, event=None):
        self.copyText(self.categoryValue.get())
        return "break"

    def pasteConceptCategory(self, event=None):
        text = self.clipboardText()
        if text is None: return "break"
        category = text.strip()
        if not category or category == "<Multiple>" or "\n" in category or "\r" in category or "\t" in category:
            messagebox.showerror("Paste category", "Copy one category name to paste.", parent=self.window)
            return "break"
        names = [name for name, in self.connection.execute("SELECT name FROM concepts")]
        matches = [name for name in names if normalizeConcept(name) == normalizeConcept(category)]
        if len(matches) != 1:
            messagebox.showerror("Paste category", "Choose an existing, unambiguous category from the Categories tab.", parent=self.window)
            return "break"
        selected = self.conceptsTable.selection()
        if not selected:
            messagebox.showinfo("Paste category", "Select a concept first.", parent=self.window)
            return "break"
        descriptions = [self.conceptsTable.set(item, "description") for item in selected]
        if self.categoryEntry.winfo_manager():
            if not self.finishCategoryEdit(): return "break"
        members = set().union(*(self.conceptMembers[name] for name in descriptions))
        custom = any(
            name in set(self.movementConcepts.values())
            for name in descriptions)
        self.applyCategoryAssignments(
            members, matches[0], descriptions if custom else members)
        return "break"

    def copyAvailableCategory(self, event=None):
        selected = self.availableConcepts.selection()
        if selected and selected[0] != "__new": self.copyText(self.availableConcepts.set(selected[0], "name"))
        else: messagebox.showinfo("Copy category", "Select a category first.", parent=self.window)
        return "break"

    def pasteAvailableCategories(self, event=None):
        text = self.clipboardText()
        if text is None: return "break"
        names = [name.strip() for name in text.splitlines()]
        if not names or any(not name or "\t" in name for name in names):
            messagebox.showerror("Paste categories", "Copy one category name per line.", parent=self.window)
            return "break"
        self.addConceptNames(names)
        return "break"
