class LoadSplitSourcesMixinManagesplitparentrows:
    def refreshParentTable(self):
        for item in self.parentTable.get_children(): self.parentTable.delete(item)
        concepts = dict(self.connection.execute(
            "SELECT movementId, concept FROM movement_concepts"))
        categories = dict(self.connection.execute(
            "SELECT description, category FROM concept_categories"))
        splitIds = {row[0] for row in self.connection.execute(
            "SELECT movementId FROM decomposition_original_movements")}
        categoryValues = sorted(
            {value for value in categories.values() if value},
            key=str.casefold)
        self.parentCategoryChoices = (
            "All categories", "Uncategorized", *categoryValues)
        self.parentCategoryPicker.configure(
            values=self.parentCategoryChoices)
        available = sorted(
                self.availableParentMovements(),
                key=lambda row: (row[1], row[0]), reverse=self.dateDescending)
        if (not self.initialSelectionApplied
                and self.initialCategories is not None):
            for movement in available:
                category = categories.get(
                    concepts.get(movement[0], movement[3]), ""
                    if concepts.get(movement[0]) != movement[3]
                    else categories.get(movement[3], ""))
                category = None if not category else category
                if (category in self.initialCategories
                        and (self.initialMonth is None
                             or movement[1].startswith(
                                 self.initialMonth))):
                    self.selectedParentIds.add(movement[0])
            self.initialSelectionApplied = True
        for movement in available:
            identifier = movement[0]
            self.parentTable.insert("", "end", iid=str(identifier), values=(
                "Yes" if identifier in self.selectedParentIds
                else "Split" if identifier in splitIds else "No",
                movement[1], concepts.get(identifier, movement[3]),
                categories.get(
                    concepts.get(identifier, movement[3]), ""
                    if concepts.get(identifier) != movement[3]
                    else categories.get(movement[3], "")),
                formatAmount(abs(movement[4])),
                "" if identifier not in splitIds else formatAmount(abs(movement[4]))),
                tags=("alreadySplit",) if identifier in splitIds else ())
        self.parentFilter.load()
        self.parentFilter.sort("date", descending=self.dateDescending)
        if self.initialCategories is not None:
            dates = {
                movement[1] for movement in available
                if movement[0] in self.selectedParentIds}
            if dates:
                self.parentFilter.setColumnFilter(
                    "date", tuple(sorted(dates)))
                self.parentFilter.setColumnFilter(
                    "category",
                    tuple("" if category is None else category
                          for category in self.initialCategories))
        self.updateParentTitle()
        self.refreshPreviewIfReady()

    def updateParentTitle(self):
        amount = assigned = total = 0
        selected = self.selectedParentIds
        for item in self.parentTable.get_children():
            current = self.parentTable.set(item, "amount")
            try: total += abs(parseBankAmount(current)) if current else 0
            except ValueError: pass
            if int(item) not in selected: continue
            if not self.covered.get(int(item), 0): continue
            values = (self.parentTable.set(item, "amount"),
                      self.parentTable.set(item, "assigned"))
            try: amount += abs(parseBankAmount(values[0])) if values[0] else 0
            except ValueError: pass
            try: assigned += abs(parseBankAmount(values[1])) if values[1] else 0
            except ValueError: pass
        self.parentSummary.set(
            f" | Total: {compactAmount(total)}"
            f" | Selected: {compactAmount(amount)}"
            f" | Assigned: {compactAmount(assigned)}")

    def filterParentMovements(self, event=None):
        selected = self.parentCategory.get()
        if selected == "All categories":
            self.parentFilter.setColumnFilter("category", None)
        else:
            self.parentFilter.setColumnFilter(
                "category", ("",) if selected == "Uncategorized" else (selected,))

    def toggleParentMovement(self, event):
        if event.state & 0x4: return
        if self.parentTable.identify_region(event.x, event.y) != "cell": return
        item = self.parentTable.identify_row(event.y)
        if not item: return
        if self.parentTable.column(
                self.parentTable.identify_column(event.x), "id") != "use":
            return
        identifier = int(item)
        if identifier in self.selectedParentIds:
            self.selectedParentIds.remove(identifier)
        else: self.selectedParentIds.add(identifier)
        if identifier in self.selectedParentIds:
            self.unlinkedParentIds.discard(identifier)
            self.unlinkedDetailKeys.clear()
        self.parentTable.set(item, "use",
                             "Yes" if identifier in self.selectedParentIds
                             else "Split" if "alreadySplit" in self.parentTable.item(item, "tags")
                             else "No")
        self.updateParentTitle()
        self.refreshPreviewIfReady()
        return "break"

    def selectParentRow(self, event):
        item = self.parentTable.identify_row(event.y)
        if not item: return "break"
        if item in self.parentTable.selection():
            self.parentTable.selection_remove(item)
        else:
            self.parentTable.selection_add(item)
        self.parentTable.focus(item)
        self.parentTable.see(item)
        return "break"

    def openParentActions(self, event):
        item = self.parentTable.identify_row(event.y)
        if not item: return
        identifier = int(item)
        self.parentTable.selection_set(item)
        menu = tk.Menu(self.parentTable, tearoff=False)
        if identifier in self.selectedParentIds:
            menu.add_command(label="Undo split...", command=self.undo)
        else:
            menu.add_command(
                label="Split selected...",
                command=lambda: (
                    self.selectedParentIds.add(identifier),
                    self.parentTable.set(item, "use", "Yes"),
                    self.updateParentTitle(),
                    self.refreshPreviewIfReady()))
        menu.add_command(
            label="Split manual...",
            command=self.addManualSplits)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
        return "break"

    def useSelectedParents(self):
        selected = {int(item) for item in self.parentTable.selection()}
        self.selectedParentIds.update(selected)
        self.unlinkedParentIds.difference_update(selected)
        if selected: self.unlinkedDetailKeys.clear()
        for item in selected:
            if self.parentTable.exists(str(item)):
                self.parentTable.set(str(item), "use", "Yes")
        self.updateParentTitle()
        self.refreshPreviewIfReady()
        if self.childDatabase.get() == self.CATEGORY_EXPENSE_MONTH:
            try:
                name = self.categoryExpenseCategory.get().strip()
                target = parseBankAmount(
                    self.categoryExpenseTarget.get())
                if not normalizeConcept(name) or target <= 0:
                    raise ValueError(
                        "Enter a category and a positive target.")
                self.createCategoryExpenseMonthRows(name, target)
            except (ValueError, sqlite3.Error) as error:
                messagebox.showerror(
                    "Category Expense Month", str(error),
                    parent=self.window)
        self.parentTable.selection_remove(
            self.parentTable.selection())

    def selectAllParents(self):
        items = self.parentTable.get_children()
        self.parentTable.selection_set(items)

    def refreshPreviewIfReady(self):
        if not hasattr(self, "table"): return
        if self.detailRows: self.preview(self.detailRows)
        else: self.showParentRows()
