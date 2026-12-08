


class ManageExpenseCategoriesMixinActions3Mixin:
    def finishCategoryDrag(self, event=None):
        if not self.dragCategoryMoved:
            self.draggedCategory = None
            return
        selected = self.draggedCategory
        self.draggedCategory = None
        self.dragCategoryMoved = False
        table = self.availableConcepts
        visible = [item for item in table.get_children() if item != "__new"]
        visibleSet = set(visible)
        moved = iter(visible)
        items = [next(moved) if item in visibleSet else item
                 for item in self.availableConceptsFilter.items if item != "__new"]
        name = table.set(selected, "name")
        self.saveCategoryTableOrder(items)
        selected = next((item for item in table.get_children()
                         if item != "__new" and table.set(item, "name") == name), None)
        if selected:
            table.selection_set(selected)
            table.see(selected)
        return "break"

    def saveCategoryTableOrder(self, items=None):
        table = self.availableConcepts
        items = items if items is not None else self.availableConceptsFilter.items
        order = [table.set(item, "name") for item in items if item != "__new"]
        if self.viewSettings.saveMany({"categoryUserOrder": order, "categoryOrderMode": "user"}):
            self.categoryUserOrder = order
            self.categoryOrderMode = "user"
            self.categoryOrderChoice.set("OrderByUser")
        self.availableConceptsFilter.sortColumn = None
        self.loadAvailableConcepts()
        self.updateExpenseCategories()

    def selectedPeriodMonthCount(self):
        allStart, allEnd = self.allMovementDateRange()
        try:
            start = date.fromisoformat(
                self.periodStart.get().strip() or allStart)
            end = date.fromisoformat(
                self.periodEnd.get().strip() or allEnd)
        except ValueError:
            return 0
        return ((end.year - start.year) * 12
                + end.month - start.month + 1)

    def categoryExpenseTotals(self):
        rows = self.categoryMonthlyExpenseTotals()
        totals = {}
        for values in rows.values():
            for category, cents in values.items():
                if category is None: continue
                totals[category] = totals.get(category, 0) + cents
        return totals

    def categoryMonthlyExpenseTotals(self):
        try:
            rows, _ = expenseCategoryTotals(
                self.categoryReportMovements(self.reportedMovements),
                self.categories, self.categoryMerges,
                self.cardRefundsOffsetExpenses.get(),
                self.monthStartDay)
        except ValueError:
            return {}
        return dict(rows)

    def categoryExpenseMeans(self):
        monthCount = self.selectedPeriodMonthCount()
        if not monthCount: return {}
        return {
            category: round(cents / monthCount)
            for category, cents in self.categoryExpenseTotals().items()}

    def addBudgetPeriod(self, startDate=None, endDate=None, parent=None):
        if startDate is not None or endDate is not None:
            return self.saveBudgetPeriod(startDate, endDate, parent)
        return self.openBudgetPeriodDialog()

    def openBudgetPeriodDialog(self, period=None):
        connection = self.connection
        parent = tk.Toplevel(self.window)
        parent.withdraw()
        parent.title("Edit Budget" if period else "Add Budget")
        parent.transient(self.window)
        parent.grab_set()
        frame = ttk.Frame(parent, padding=10)
        frame.pack(fill="both", expand=True)
        nameValue = tk.StringVar(value=period[3] if period else suggestBudgetName(
            name for _, _, _, name in self.budgetPeriods))
        startValue = tk.StringVar(value=(period[1] or "From beginning") if period else suggestBudgetStart(self.budgetPeriods))
        automatic = period and connection.execute(
            "SELECT autoEnd FROM category_budget_periods WHERE id = ?", (period[0],)).fetchone()
        endValue = tk.StringVar(value=(period[2] or "Until the end") if period and not (automatic and automatic[0]) else "Until the end")
        frame.columnconfigure(0, weight=1)
        ttk.Label(frame, text="Budget name:").grid(row=0, column=0, sticky="w")
        nameEntry = ttk.Entry(frame, textvariable=nameValue, width=24)
        nameEntry.grid(row=1, column=0, sticky="ew", pady=(2, 8))
        ttk.Label(frame, text="Start date:").grid(row=2, column=0, sticky="w")
        startEntry = ttk.Entry(frame, textvariable=startValue, width=14)
        startEntry.grid(row=3, column=0, sticky="ew", pady=(2, 8))
        ttk.Button(frame, text="Calendar...", command=lambda: showDateCalendar(parent, startValue, "From beginning")).grid(
            row=3, column=1, padx=(8, 0), pady=(2, 8))
        ttk.Radiobutton(
            frame, text="From beginning", variable=startValue,
            value="From beginning").grid(
                row=3, column=2, padx=(8, 0), pady=(2, 8))
        ttk.Label(frame, text="End date:").grid(row=4, column=0, sticky="w")
        endEntry = ttk.Entry(frame, textvariable=endValue, width=14)
        endEntry.grid(row=5, column=0, sticky="ew", pady=(2, 8))
        ttk.Button(frame, text="Calendar...", command=lambda: showDateCalendar(parent, endValue, "Until the end")).grid(
            row=5, column=1, padx=(8, 0), pady=(2, 8))
        ttk.Radiobutton(
            frame, text="Until the end", variable=endValue,
            value="Until the end").grid(
                row=5, column=2, padx=(8, 0), pady=(2, 8))
        note = "YYYY-MM-DD or day number. Open end follows the next budget."
        ttk.Label(frame, text=note).grid(
            row=6, column=0, columnspan=3, sticky="w")
        buttons = ttk.Frame(frame)
        buttons.grid(row=7, column=0, columnspan=3, sticky="ew", pady=(10, 0))
        def save():
            if self.connection is not connection:
                messagebox.showerror("Budget period", "The active database changed. Try again.", parent=parent)
                return
            if self.saveBudgetPeriod(startValue.get(), endValue.get(), parent, nameValue.get(),
                                     period[0] if period else None):
                parent.destroy()
        ttk.Button(buttons, text="Save" if period else "Add", command=save).pack(side="left")
        ttk.Button(buttons, text="Cancel", command=parent.destroy).pack(side="right")
        parent.bind("<Return>", lambda event: save())
        parent.bind("<Escape>", lambda event: parent.destroy())
        parent.update_idletasks()
        parent.minsize(parent.winfo_reqwidth(), parent.winfo_reqheight())
        scheduleToolWindowPlacement(parent)
        nameEntry.focus_set()
        return parent

    def saveBudgetPeriod(self, startDate, endDate, parent=None, name=None, periodId=None):
        return saveBudgetPeriodAction(self, startDate, endDate, parent, name, periodId)

    def deleteBudgetPeriod(self, period, parent=None, connection=None):
        if not self.finishCategoryBudget(): return False
        return deleteBudgetPeriodAction(self, period, parent, connection)
