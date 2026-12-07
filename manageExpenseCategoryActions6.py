


class ManageExpenseCategoriesMixinActions6Mixin:
    def openCategoryName(self, item):
        bounds = self.availableConcepts.bbox(item, "name")
        if not bounds: return "break"
        self.renameCategoryItem = item
        self.renameCategoryName = self.availableConcepts.set(item, "name")
        self.renameCategoryValue.set(self.renameCategoryName)
        x, y, width, height = bounds
        self.renameCategoryEntry.place(x=x, y=y, width=width, height=height)
        self.renameCategoryEntry.focus_set()
        self.renameCategoryEntry.selection_range(0, "end")
        return "break"

    def moveRenameCategoryEdit(self, event=None):
        item = self.renameCategoryItem
        if item is None: return "break"
        table = self.availableConcepts
        rows = table.get_children()
        name = self.renameCategoryValue.get().strip()
        if not self.finishRenameCategory(): return "break"
        current = next((row for row in table.get_children()
                        if row != "__new" and table.set(row, "name") == name), None)
        columns = (
            "name", "type",
            *(("merged",) if self.showCategoryMerges else ()),
            *(column for column in table["columns"]
              if column.startswith("budget")))
        target = nextEditableCell(table, current, "name", columns, rows, item)
        if target is None and current is None and "__new" in table.get_children():
            target = ("__new", "name")
        self.openCategoryEditTarget(target)
        return "break"

    def finishRenameCategory(self, event=None):
        if not self.renameCategoryEntry.winfo_manager(): return True
        old, new = self.renameCategoryName, self.renameCategoryValue.get().strip()
        if new == old:
            self.cancelRenameCategory()
            return True
        if not self.renameCategory(old, new): return False
        self.renameCategoryEntry.place_forget()
        self.renameCategoryName = None
        self.renameCategoryItem = None
        return True

    def renameCategory(self, old, new):
        return renameCategoryAction(self, old, new)

    def cancelRenameCategory(self, event=None):
        self.renameCategoryEntry.place_forget()
        self.renameCategoryName = None
        self.renameCategoryItem = None
        self.renameCategoryValue.set("")
        return "break"

    def editNewCategory(self, event):
        if self.availableConcepts.identify_region(event.x, event.y) != "cell": return
        if self.availableConcepts.identify_row(event.y) != "__new": return
        return self.openNewCategory()

    def openNewCategory(self):
        bounds = self.availableConcepts.bbox("__new", "name")
        if bounds:
            x, y, width, height = bounds
            self.newCategoryEntry.place(x=x, y=y, width=width, height=height)
            self.newCategoryEntry.focus_set()
        return "break"

    def moveNewCategoryEdit(self, event=None):
        name = self.newConcept.get().strip()
        if not self.finishNewCategory(): return "break"
        table = self.availableConcepts
        rows = table.get_children()
        item = next((row for row in rows
                     if row != "__new" and table.set(row, "name") == name), None)
        columns = (
            "name", "type",
            *(("merged",) if self.showCategoryMerges else ()),
            *(column for column in table["columns"]
              if column.startswith("budget")))
        target = nextEditableCell(table, item, "name", columns, rows, "__new") if item else None
        self.openCategoryEditTarget(target or ("__new", "name"))
        return "break"

    def finishNewCategory(self, event=None):
        if not self.newCategoryEntry.winfo_manager(): return True
        if self.newConcept.get().strip() and not self.addConcept(): return False
        self.newConcept.set("")
        self.newCategoryEntry.place_forget()
        return True

    def cancelNewCategory(self, event=None):
        self.newConcept.set("")
        self.newCategoryEntry.place_forget()
        return "break"

    def showCategoryMenu(self, event):
        if self.availableConcepts.identify_region(event.x, event.y) == "heading":
            columnId = self.availableConcepts.identify_column(event.x)
            column = self.availableConcepts.column(columnId, "id") if columnId else ""
            if column.startswith("budget"):
                period = next((period for period in self.budgetPeriods if period[0] == int(column[6:])), None)
                if period:
                    menu = tk.Menu(self.availableConcepts, tearoff=False)
                    menu.add_command(label="Edit Budget...", command=lambda: self.openBudgetPeriodDialog(period))
                    menu.add_command(
                        label="Delete Budget...", command=lambda connection=self.connection: self.deleteBudgetPeriod(
                            period, connection=connection))
                    try: menu.tk_popup(event.x_root, event.y_root)
                    finally: menu.grab_release()
                    return "break"
        item = self.availableConcepts.identify_row(event.y)
        if item and item != "__new": self.availableConcepts.selection_set(item)
        self.categoryMenu.entryconfigure(
            "Check movements", state="normal" if item and item != "__new" else "disabled")
        try:
            self.categoryMenu.tk_popup(event.x_root, event.y_root)
        finally:
            self.categoryMenu.grab_release()

    def checkCategoryMovements(self):
        selected = self.availableConcepts.selection()
        if not selected or selected[0] == "__new": return
        category = self.availableConcepts.set(selected[0], "name")
        if not self.finishMovementAmountEdit() or not self.finishMovementConceptEdit() or not self.finishMovementCategoryEdit():
            return
        if not self.viewSettings.saveMany({"movementsFilters": {}, "movementsText": ""}):
            return
        self.tableFilter.columnFilters.clear()
        self.tableFilter.text.set("")
        self.selectMonthlyMovements(
            None, None, f"Category: {category}", {category}, allDates=True)

    def deleteCategory(self):
        return deleteCategoryAction(self)

    def addConcept(self, event=None):
        if not self.addConceptNames([self.newConcept.get().strip()]): return False
        self.newConcept.set("")
        return True

    def addConceptNames(self, names):
        return addConceptNamesAction(self, names)

    def importCategoryColors(self):
        return importCategoryColorsAction(self)
