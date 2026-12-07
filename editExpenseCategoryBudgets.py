class ManageExpenseCategoriesMixinActions5MixinEditexpensecategorybudgets:
    def cancelCategoryType(self, event=None):
        self.categoryTypeEditor.place_forget()
        self.categoryTypeEdit = None
        return "break"

    def editCategoryBudget(self, event):
        item = self.availableConcepts.identify_row(event.y)
        column = self.availableConcepts.column(
            self.availableConcepts.identify_column(event.x), "id")
        if not item or item == "__new" or not column.startswith("budget"): return
        return self.openCategoryBudget(item, column)

    def openCategoryBudget(self, item, column):
        bounds = self.availableConcepts.bbox(item, column)
        if not bounds: return "break"
        if not self.finishCategoryBudget(): return "break"
        self.budgetEdit = (item, int(column[6:]), self.connection)
        self.budgetValue.set(self.availableConcepts.set(item, column))
        x, y, width, height = bounds
        self.budgetEditor.place(x=x, y=y, width=width, height=height)
        self.budgetEditor.focus_set()
        self.budgetEditor.selection_range(0, "end")
        return "break"

    def moveCategoryBudgetEdit(self, event=None):
        if not self.budgetEdit: return "break"
        item, periodId, _ = self.budgetEdit
        table = self.availableConcepts
        rows = table.get_children()
        if not self.finishCategoryBudget(): return "break"
        columns = (
            "name", "type",
            *(("merged",) if self.showCategoryMerges else ()),
            *(column for column in table["columns"]
              if column.startswith("budget")))
        target = nextEditableCell(table, item, f"budget{periodId}", columns, rows, item)
        self.openCategoryEditTarget(target)
        return "break"

    def openCategoryEditTarget(self, target):
        if not target or not revealTableCell(self.availableConcepts, *target): return
        item, column = target
        if item == "__new": self.openNewCategory()
        elif column == "name": self.openCategoryName(item)
        elif column == "type": self.openCategoryType(item)
        elif column == "merged": self.openCategoryMerge(item)
        else: self.openCategoryBudget(item, column)

    def finishCategoryBudget(self, event=None):
        if not self.budgetEditor.winfo_manager() or not self.budgetEdit: return True
        item, periodId, connection = self.budgetEdit
        if connection is not self.connection:
            self.cancelCategoryBudget()
            return False
        category = self.availableConcepts.set(item, "name")
        text = self.budgetValue.get().strip()
        try:
            cents = parseBankAmount(text) if text else None
            with connection:
                if cents is None:
                    connection.execute(
                        "DELETE FROM category_budgets "
                        "WHERE category = ? AND budgetPeriodId = ?",
                        (category, periodId))
                else:
                    connection.execute(
                        "INSERT INTO category_budgets "
                        "(category, budgetPeriodId, cents) VALUES (?, ?, ?) "
                        "ON CONFLICT(category, budgetPeriodId) "
                        "DO UPDATE SET cents = excluded.cents",
                        (category, periodId, cents))
        except (ValueError, sqlite3.Error) as error:
            messagebox.showerror("Budget", str(error), parent=self.window)
            return False
        self.availableConcepts.set(
            item, f"budget{periodId}", "" if cents is None else formatAmount(cents))
        self.budgetEditor.place_forget()
        self.budgetEdit = None
        self.budgetValue.set("")
        if cents is None: self.categoryBudgets.pop((category, periodId), None)
        else: self.categoryBudgets[(category, periodId)] = cents
        self.updateBudgetHeading(periodId)
        self.updateExpenseCategories()
        return True

    def updateBudgetHeading(self, periodId):
        period = next((period for period in self.budgetPeriods if period[0] == periodId), None)
        if period is None: return
        total = sum(cents for (_, identifier), cents in self.categoryBudgets.items() if identifier == periodId)
        column = f"budget{periodId}"
        title = f"{period[3] or 'Budget'} · {formatAmount(total)}"
        self.availableConcepts.heading(column, text=title)
        width = font.nametofont("TkHeadingFont", root=self.availableConcepts).measure(title) + 30
        if width > self.availableConcepts.column(column, "width"):
            self.availableConcepts.column(column, width=width)

    def cancelCategoryBudget(self, event=None):
        self.budgetEditor.place_forget()
        self.budgetEdit = None
        self.budgetValue.set("")
        return "break"

    def editCategoryName(self, event):
        item = self.availableConcepts.identify_row(event.y)
        if not item or item == "__new" or self.availableConcepts.identify_column(event.x) != "#1": return
        return self.openCategoryName(item)
