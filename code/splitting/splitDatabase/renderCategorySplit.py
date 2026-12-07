class RenderCategorySplitMixin:
    def refreshCategorySplitRows(self):
        if self.childDatabase.get() != self.CATEGORY_SPLIT: return
        if not self.splitCategories or not self.parentMovements():
            self.detailRows = []
            self.previewCandidates = []
            self.assignments = []
            self.recalculate()
            return
        try:
            rows = []
            candidates = []
            monthLimits = {}
            for parent in sorted(
                    self.parentMovements(),
                    key=lambda movement: (movement[1], movement[0])):
                month = parent[1][:7]
                limits = monthLimits.setdefault(
                    month, self.categorySplitLimits())
                for category, cents in self.categorySplitAmounts(
                        abs(parent[4]), limits).items():
                    if cents <= 0: continue
                    rows.append((
                        -len(rows) - 1, parent[1], "Gasto",
                        category, cents, parent[5]))
                    candidates.append((
                        parent, parent[1], category, cents,
                        parent[5]))
                    self.childCategories[category] = category
                    if category in limits:
                        limits[category] = max(
                            0, limits[category] - cents)
            self.detailRows = rows
            self.previewCandidates = candidates
            self.manualRows = set(range(len(candidates)))
            self.included = {
                index: True for index in range(len(candidates))}
            self.factors = {
                index: Decimal("1")
                for index in range(len(candidates))}
            self.recalculate()
        except ValueError:
            return

    def openCategoryExpenseMonth(self):
        parents = self.parentMovements()
        if not parents:
            messagebox.showinfo(
                "Select parent movements",
                "Select one or more parent movements first.",
                parent=self.window)
            self.childDatabase.set(self.MANUAL_SPLIT)
            return
        window = tk.Toplevel(self.window)
        configureToolWindow(
            window, "Category Expense Month", "520x240")
        window.transient(self.window)
        window.grab_set()
        frame = ttk.Frame(window, padding=12)
        frame.pack(fill="both", expand=True)
        category = tk.StringVar()
        values = [row[0] for row in self.connection.execute(
            "SELECT name FROM concepts ORDER BY name")]
        ttk.Label(frame, text="Category:").grid(
            row=0, column=0, sticky="w")
        picker = ttk.Combobox(
            frame, textvariable=category, values=values, width=28)
        picker.grid(row=0, column=1, sticky="ew", padx=(8, 0))
        target = tk.StringVar()
        ttk.Label(frame, text="Monthly target:").grid(
            row=1, column=0, sticky="w", pady=(12, 0))
        ttk.Entry(frame, textvariable=target, width=14).grid(
            row=1, column=1, sticky="w", padx=(8, 0), pady=(12, 0))
        frame.columnconfigure(1, weight=1)
        def create():
            try:
                name = category.get().strip()
                targetCents = parseBankAmount(target.get())
                if not normalizeConcept(name) or targetCents <= 0:
                    raise ValueError(
                        "Enter a category and a positive monthly target.")
                self.createCategoryExpenseMonthRows(name, targetCents)
                window.destroy()
            except (ValueError, sqlite3.Error) as error:
                messagebox.showerror(
                    "Category Expense Month", str(error),
                    parent=window)
        actions = ttk.Frame(frame)
        actions.grid(
            row=2, column=0, columnspan=2, sticky="ew", pady=(20, 0))
        ttk.Button(actions, text="Create",
                   command=create).pack(side="right")
        ttk.Button(actions, text="Cancel",
                   command=window.destroy).pack(
                       side="right", padx=(0, 6))
        picker.focus_set()

    def createCategoryExpenseMonthRows(
            self, category, targetCents):
        parents = sorted(
            self.parentMovements(), key=lambda row: (row[1], row[0]))
        categories = dict(self.connection.execute(
            "SELECT description, category FROM concept_categories"))
        concepts = dict(self.connection.execute(
            "SELECT movementId, concept FROM movement_concepts"))
        selectedIds = {row[0] for row in parents}
        existing = {}
        for movement in getMovements(self.connection):
            if movement[0] in selectedIds: continue
            if movement[2].casefold() not in ("gasto", "expense"): continue
            if self.categoryForMovement(
                    movement, concepts, categories) != category: continue
            month = movement[1][:7]
            existing[month] = existing.get(month, 0) + abs(movement[4])
        rows = []
        remainingByMonth = {}
        for parent in parents:
            month = parent[1][:7]
            remaining = remainingByMonth.setdefault(
                month, max(0, targetCents - existing.get(month, 0)))
            amount = min(remaining, abs(parent[4]))
            if not amount: continue
            description = f"{category} month target"
            rows.append((
                -len(rows) - 1, parent[1], "Gasto",
                description, amount, parent[5]))
            remainingByMonth[month] -= amount
        if not rows:
            raise ValueError(
                "No selected parent amount is available for the monthly target.")
        self.childCategories = {row[3]: category for row in rows}
        self.detailRows = rows
        self.defaultFactor.set("1")
        self.preview(rows)

    def categoryForMovement(self, movement, concepts, categories):
        concept = concepts.get(movement[0], movement[3])
        if concept != movement[3]:
            return categories.get(concept, "")
        return categories.get(movement[3], "")
