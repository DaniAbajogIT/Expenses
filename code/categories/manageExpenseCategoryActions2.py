


class ManageExpenseCategoriesMixinActions2Mixin:
    def loadAvailableConcepts(self):
        names, colors, categoryTypes, merges, periods, budgets = loadCategoryState(
            self.connection, self.activeDateDescending)
        self.categoryColors = colors
        self.categoryTypes = categoryTypes
        self.categoryMerges = merges
        self.reportedMovements = self.reportMovements(self.movements)
        self.categoryNames = names
        self.budgetPeriods = periods
        self.categoryBudgets = budgets
        latestBudget = max(
            periods,
            key=lambda period: (period[1] or "", period[0]),
            default=None)
        orderedPeriods = (
            (latestBudget, *(period for period in periods
                             if period != latestBudget))
            if latestBudget is not None else ())
        budgetColumns = tuple(
            f"budget{identifier}"
            for identifier, _, _, _ in orderedPeriods)
        spendingMonths = categorySpendingMonths(
            self.selectedMonths,
            (month for month, _, _ in self.monthlyChart.rows),
            self.categorySpendingMonths,
            self.activeDateDescending)
        spendingColumns = tuple(
            f"spent{month.replace('-', '')}" for month in spendingMonths)
        orderedColumns = (
            "name",
            *budgetColumns[:1], *spendingColumns,
            *budgetColumns[1:], "type", "merged", "mean", "total")
        displayedColumns = (
            orderedColumns if self.showCategoryMerges
            else tuple(
                column for column in orderedColumns
                if column != "merged"))
        self.availableConcepts.configure(displaycolumns=())
        self.availableConcepts.configure(columns=orderedColumns)
        self.availableConcepts.configure(
            displaycolumns=displayedColumns)
        self.availableConcepts.heading("name", text="Category")
        self.availableConcepts.heading("type", text="Type")
        self.availableConcepts.heading("merged", text="Merged into")
        self.availableConcepts.heading("total", text="Total")
        self.availableConcepts.heading("mean", text="Mean")
        self.availableConcepts.column("name", width=240)
        self.availableConcepts.column(
            "type", width=100, minwidth=85, stretch=True)
        self.availableConcepts.column("merged", width=180)
        self.availableConcepts.column("total", width=110, anchor="e")
        self.availableConcepts.column("mean", width=110, anchor="e")
        monthTotals = self.categoryMonthlyExpenseTotals()
        for month, column in zip(spendingMonths, spendingColumns):
            monthName = (
                "January", "February", "March", "April", "May", "June",
                "July", "August", "September", "October", "November",
                "December")[int(month[5:7]) - 1]
            spent = sum(monthTotals.get(month, {}).values())
            title = f"{monthName} · {formatAmount(spent)}"
            self.availableConcepts.heading(column, text=title)
            width = max(
                120,
                font.nametofont(
                    "TkHeadingFont",
                    root=self.availableConcepts).measure(title) + 30)
            self.availableConcepts.column(column, width=width, anchor="e")
        for column, (_, startDate, endDate, name) in zip(
                budgetColumns, orderedPeriods):
            identifier = int(column[6:])
            total = sum(
                cents for (category, period), cents in budgets.items()
                if period == identifier)
            title = (
                f"Budget {name}" if name else "Budget"
            ) + f" · {formatAmount(total)}"
            self.availableConcepts.heading(column, text=title)
            width = max(140, font.nametofont("TkHeadingFont", root=self.availableConcepts).measure(title) + 30)
            self.availableConcepts.column(column, width=width, anchor="e")
        self.applyCategoryRowColors()
        self.availableConceptsFilter.clear(False)
        totals = self.categoryExpenseTotals()
        if self.categoryOrderMode == "user":
            created = [
                name for name, in self.connection.execute(
                    "SELECT name FROM concepts ORDER BY rowid")]
            current = [
                name for name in self.categoryUserOrder
                if name in names]
            current.extend(
                name for name in created if name not in current)
            order = {name: index for index, name in enumerate(current)}
            names.sort(key=lambda name: (order.get(name, len(order)), name.casefold(), name))
        else:
            names.sort(key=lambda name: (-totals.get(self.categoryMerges.get(name, name), 0),
                                         name.casefold(), name))
        self.expenseCategoryChart.categoryOrder = list(names)
        monthCount = self.selectedPeriodMonthCount()
        for name in names:
            target = self.categoryMerges.get(name, name)
            total = totals.get(target, 0)
            mean = round(total / monthCount) if monthCount else 0
            spendingValues = [
                formatAmount(monthTotals.get(month, {}).get(target, 0))
                for month in spendingMonths]
            budgetValues = {
                identifier: (
                    formatAmount(budgets[(name, identifier)])
                    if (name, identifier) in budgets else "")
                for identifier, _, _, _ in orderedPeriods}
            self.availableConcepts.insert(
                "", "end",
                values=(
                    name,
                    categoryTypes.get(name, "Variable"),
                    *(budgetValues[int(column[6:])]
                      for column in budgetColumns[:1]),
                    *spendingValues,
                    *(budgetValues[int(column[6:])]
                      for column in budgetColumns[1:]),
                    self.categoryMerges.get(name, ""),
                    formatAmount(mean), formatAmount(total)))
        self.availableConcepts.insert(
            "", "end", iid="__new",
            values=(
                "", "",
                *("" for _ in budgetColumns[:1]),
                *("" for _ in spendingMonths),
                *("" for _ in budgetColumns[1:]),
                "", "", ""),
            tags=("newCategory",))
        self.availableConceptsFilter.load()
        self.categoryEntry.configure(values=("", *names))
        return names

    def changeCategorySpendingMonthCount(self, event=None):
        try:
            count = int(self.categorySpendingMonthCount.get())
            if not 1 <= count <= 24: raise ValueError
        except (TypeError, ValueError):
            self.categorySpendingMonthCount.set(
                str(self.categorySpendingMonths))
            messagebox.showerror(
                "Months shown", "Enter a number from 1 to 24.",
                parent=self.window)
            return False
        if count == self.categorySpendingMonths: return True
        if not self.viewSettings.save(
                "categorySpendingMonths", count):
            self.categorySpendingMonthCount.set(
                str(self.categorySpendingMonths))
            return False
        self.categorySpendingMonths = count
        self.loadAvailableConcepts()
        return True

    def toggleCategoryMerges(self):
        selection = self.availableConcepts.selection()
        selectedName = (
            self.availableConcepts.set(selection[0], "name")
            if selection else "")
        self.showCategoryMerges = True
        self.loadAvailableConcepts()
        if selectedName:
            item = next((
                row for row in self.availableConcepts.get_children()
                if self.availableConcepts.set(row, "name")
                == selectedName), None)
            if item:
                self.availableConcepts.selection_set(item)

    def changeCategoryOrder(self, event=None):
        mode = "user" if self.categoryOrderChoice.get() == "OrderByUser" else "amount"
        if not self.finishCategoryBudget() or not self.finishRenameCategory() or not self.finishNewCategory():
            self.categoryOrderChoice.set("OrderByUser" if self.categoryOrderMode == "user" else "OrderByAmount")
            return
        if not self.viewSettings.save("categoryOrderMode", mode):
            self.categoryOrderChoice.set("OrderByUser" if self.categoryOrderMode == "user" else "OrderByAmount")
            return
        self.categoryOrderMode = mode
        if mode == "user" and not self.categoryUserOrder:
            self.categoryUserOrder = [
                name for name, in self.connection.execute(
                    "SELECT name FROM concepts ORDER BY rowid")]
        self.availableConceptsFilter.sortColumn = None
        self.loadAvailableConcepts()
        self.updateExpenseCategories()

    def startCategoryDrag(self, event):
        self.draggedCategory = None
        self.dragCategoryMoved = False
        table = self.availableConcepts
        if event.state & 5 or table.identify_region(event.x, event.y) != "cell": return
        item = table.identify_row(event.y)
        if not item or item == "__new": return
        if not self.finishCategoryBudget() or not self.finishRenameCategory() or not self.finishNewCategory():
            return "break"
        item = table.identify_row(event.y)
        if not item or item == "__new": return
        self.draggedCategory = item
        self.dragCategoryY = event.y

    def dragCategory(self, event):
        if self.draggedCategory is None or abs(event.y - self.dragCategoryY) < 4: return
        table = self.availableConcepts
        visible = [item for item in table.get_children() if item != "__new"]
        target = table.identify_row(event.y)
        if target == "__new" and visible: target = visible[-1]
        if not target or target == self.draggedCategory or target not in visible: return
        table.move(self.draggedCategory, "", visible.index(target))
        self.dragCategoryMoved = True
        return "break"
