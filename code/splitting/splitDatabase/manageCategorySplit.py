class ManageCategorySplitMixin:
    def openCategorySplitChoicesFromMenu(self):
        self.categorySplitAfter = None
        if self.window.winfo_exists():
            self.openCategorySplitChoices()

    def openCategorySplitChoices(self):
        categories = [row[0] for row in self.connection.execute(
            "SELECT name FROM concepts ORDER BY name")]
        window = tk.Toplevel(self.window)
        configureToolWindow(
            window, "Split categories", "420x420")
        window.transient(self.window)
        window.grab_set()
        frame = ttk.Frame(window, padding=12)
        frame.pack(fill="both", expand=True)
        choices = tk.Listbox(frame, selectmode="extended", exportselection=False)
        choices.pack(fill="both", expand=True)
        choices.insert("end", *categories)
        for index, category in enumerate(categories):
            if category in self.splitCategories:
                choices.selection_set(index)
        actions = ttk.Frame(frame)
        actions.pack(fill="x", pady=(10, 0))
        def accept():
            selected = set(choices.curselection())
            self.splitCategories = [
                category for index, category in enumerate(categories)
                if index in selected]
            self.splitCategoryLimits = {
                category: self.splitCategoryLimits.get(category, "Equal")
                for category in self.splitCategories}
            window.destroy()
            self.buildCategorySplitEditors()
            self.refreshCategorySplitRows()
        ttk.Button(
            actions, text="Apply", command=accept).pack(
                side="right")
        ttk.Button(
            actions, text="Cancel", command=window.destroy).pack(
                side="right", padx=(0, 6))

    def buildCategorySplitEditors(self):
        for child in self.categorySplitEditors.winfo_children():
            child.destroy()
        for category in self.splitCategories:
            group = ttk.Frame(self.categorySplitEditors)
            group.pack(side="left", padx=(0, 8))
            ttk.Label(group, text=f"{category}:").pack(
                side="left")
            value = tk.StringVar(
                value=self.splitCategoryLimits.get(
                    category, "Equal"))
            value.trace_add(
                "write",
                lambda *args, category=category, value=value:
                    self.saveCategorySplitLimit(category, value.get()))
            ttk.Entry(group, textvariable=value, width=9).pack(
                side="left", padx=(3, 0))
            self.splitCategoryLimits[category] = value.get()

    def saveCategorySplitLimit(self, category, value):
        self.splitCategoryLimits[category] = value
        self.refreshCategorySplitRows()

    def categorySplitLimits(self):
        limits = {}
        for category in self.splitCategories:
            text = self.splitCategoryLimits.get(
                category, "Equal").strip()
            if not text or text.casefold() == "equal": continue
            try: limits[category] = parseBankAmount(text)
            except ValueError:
                raise ValueError(
                    f"Enter a valid limit for {category} or Equal.")
            if limits[category] < 0:
                raise ValueError(
                    f"The limit for {category} cannot be negative.")
        return limits

    def categorySplitAmounts(self, total, limits=None):
        limits = dict(
            self.categorySplitLimits() if limits is None else limits)
        remaining = total
        pending = list(self.splitCategories)
        amounts = {}
        while pending:
            equal = remaining // len(pending)
            capped = [
                category for category in pending
                if category in limits
                and limits[category] < equal]
            if not capped:
                for category in pending[:-1]:
                    amounts[category] = equal
                    remaining -= equal
                if pending: amounts[pending[-1]] = remaining
                break
            for category in capped:
                amounts[category] = limits[category]
                remaining -= limits[category]
                pending.remove(category)
            if remaining < 0: remaining = 0
        return amounts
