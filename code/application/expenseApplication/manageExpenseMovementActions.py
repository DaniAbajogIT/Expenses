class ManageExpenseMovementActionsMixin:
    def addMovement(self):
        try:
            types = {label: value for value, label in movementLabels.items()}
            saveMovement(self.connection, self.movementDate.get(), types.get(self.movementType.get(), self.movementType.get()), self.description.get(), self.amount.get())
            self.refresh()
        except ValueError as error:
            messagebox.showerror("Invalid data", str(error), parent=self.window)
            return
        except sqlite3.Error as error:
            messagebox.showerror("Database error", str(error), parent=self.window)
            return
        self.description.set("")
        self.amount.set("")

    def deleteMovement(self, table=None):
        if table is None: table = self.activeMovementTable()
        selection = table.selection()
        if not selection:
            messagebox.showinfo("Delete movements", "Select the movements to delete.", parent=self.window)
            return
        if not messagebox.askyesno("Delete movements", f"Delete {len(selection)} movements from the database?", parent=self.window): return
        try:
            identifiers = {self.movementItem(item)[0] for item in selection}
            deleteMovements(self.connection, identifiers)
            self.refresh()
            if table is self.duplicatesTable and not self.duplicatesTable.get_children():
                self.closeDuplicates()
        except sqlite3.Error as error:
            messagebox.showerror("Database error", str(error), parent=self.window)

    def selectAll(self):
        table = self.activeMovementTable()
        table.selection_set(table.get_children())

    def activeMovementTable(self):
        return self.table

    def acceptDuplicates(self, table=None):
        return acceptDuplicatesAction(self, table)

    def rejectDuplicates(self, table=None):
        return rejectDuplicatesAction(self, table)

    def findAllDuplicates(self):
        self.showAccepted.set(True)
        self.refresh()

    def editBalance(self):
        window = tk.Toplevel(self.window)
        window.title("Balance")
        window.geometry("360x130")
        window.minsize(320, 120)
        scheduleToolWindowPlacement(window)
        frame = ttk.Frame(window, padding=12)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Balance:").pack(side="left")
        entry = ttk.Entry(
            frame, textvariable=self.adjustmentValue, width=14)
        entry.pack(side="left", padx=(6, 12))
        def save():
            if self.saveBalanceAdjustment(): window.destroy()
        ttk.Button(frame, text="Save", command=save).pack(side="left")
        window.bind("<Return>", lambda event: save())
        entry.focus_set()
        entry.selection_range(0, "end")

    def saveBalanceAdjustment(self, event=None):
        return saveBalanceAdjustmentAction(self)

    def updateDatabaseLabel(self):
        path = self.connection.execute("PRAGMA database_list").fetchone()[2]
        self.databaseLabel.set(f"Active database: {path or '(new, unsaved)'}")
        self.duplicatesDatabaseLabel.set(self.databaseLabel.get())
        if self.tabWorkspace is not None:
            title = Path(path).name if path else "Untitled (unsaved)"
            self.tabWorkspace.databaseTabs.tab(self.contentWindow, text=title)

    def changeDateOrder(self):
        descending = self.dateDescending.get()
        if not self.finishCategoryEdit() or not self.finishMovementCategoryEdit() or not self.finishNewCategory():
            self.dateDescending.set(self.activeDateDescending)
            return
        if not self.viewSettings.saveMany({
                "dateDescending": descending, "movementsSort": None,
                "duplicatesSort": None, "dynamicSort": None}):
            self.dateDescending.set(self.activeDateDescending)
            return
        self.activeDateDescending = descending
        self.monthlyChart.dateDescending = descending
        self.expenseCategoryChart.dateDescending = descending
        self.monthlyTable.monthDescending = descending
        for tableFilter in (self.tableFilter, self.duplicatesTable.tableFilter,
                            self.monthlyTable.tableFilter):
            tableFilter.sortColumn = None
        self.refresh()

    def clearMovements(self):
        try:
            count = self.connection.execute("SELECT COUNT(*) FROM movements").fetchone()[0]
            if not count:
                messagebox.showinfo("Clear database", "The active database is already empty.", parent=self.window)
                return
            effect = "The change takes effect immediately" if self.isTemporary else "The change will be saved immediately"
            if not messagebox.askyesno(
                "Clear database",
                f"All {count} movements will be deleted from the active database, including those hidden by filters. "
                f"{effect}. It can be recovered with Undo. Continue?",
                parent=self.window,
            ): return
            clearMovements(self.connection)
            self.refresh()
        except sqlite3.Error as error:
            messagebox.showerror("Clear failed", str(error), parent=self.window)
