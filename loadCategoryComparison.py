class LoadCategoryComparisonMixin:
    def categories(self, connection):
        return dict(connection.execute(
            "SELECT name, color FROM concepts ORDER BY name"))

    def changeParentDatabase(self, event=None):
        self.connection = self.databaseChoices[self.parentDatabase.get()]
        self.refresh()

    def changeChildDatabase(self, event=None):
        name = self.childDatabase.get()
        if not name: return
        if name == self.SELECT_DATABASE:
            self.openDatabase()
            return
        self.childConnection = self.databaseChoices[name]
        self.refresh()

    def openDatabase(self):
        path = filedialog.askopenfilename(
            parent=self.window, title="Select child database",
            filetypes=(("SQLite database", "*.sqlite3 *.db"), ("All files", "*.*")))
        if not path:
            self.childDatabase.set("")
            return
        try:
            connection = openExistingDatabase(path)
            if self.ownedConnection is not None: self.ownedConnection.close()
            self.ownedConnection = connection
            label = Path(path).name
            self.databaseChoices[label] = connection
            self.childPicker.configure(values=tuple(dict.fromkeys((
                *self.databaseChoices, self.SELECT_DATABASE))))
            self.childDatabase.set(label)
            self.childConnection = connection
            self.refresh()
        except (sqlite3.Error, OSError, ValueError) as error:
            messagebox.showerror("Cannot open database", str(error),
                                 parent=self.window)

    def refresh(self):
        if self.childConnection is None: return
        self.newParentCategories.clear()
        self.newChildCategories.clear()
        self.pendingParentColors.clear()
        self.parentColors = self.categories(self.connection)
        self.childColors = self.categories(self.childConnection)
        childByName = {name.casefold(): name for name in self.childColors}
        used = set()
        rows = []
        for parent in self.parentColors:
            child = childByName.get(parent.casefold(), "")
            if child: used.add(child)
            rows.append((parent, child))
        rows.extend(("", child) for child in self.childColors if child not in used)
        self.cancelEdit()
        for item in self.table.get_children(): self.table.delete(item)
        for index, (parent, child) in enumerate(rows):
            item = str(index)
            self.table.insert(
                "", "end", iid=item,
                values=(parent, "", child, "", ""))
            self.colorRow(item)
        self.tableFilter.load()
        for delay in (0, 50, 200):
            self.scheduleMatchButtons(delay)
        self.summary.set(
            f" |  Parent: {len(self.parentColors)}"
            f"  |  Child: {len(self.childColors)}"
            f"  |  Matched: {sum(bool(row[1]) for row in rows)}")
