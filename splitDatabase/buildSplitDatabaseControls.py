class BuildSplitDatabaseControlsMixin:
    def buildSplitDatabaseControls(self, connection, initialCategory, initialMonth, splitInCategories, splitInOtherSql):
        frame = ttk.Frame(self.window, padding=10)
        frame.pack(fill="both", expand=True)
        databaseControls = createResponsiveToolbar(frame)
        self.parentDatabase = tk.StringVar()
        parentPicker = ttk.Combobox(
            databaseControls, textvariable=self.parentDatabase,
            values=tuple(self.databaseChoices), state="readonly", width=28)
        parentPicker.pack(side="left", padx=(4, 16))
        parentPicker.bind("<<ComboboxSelected>>", self.changeParentDatabase)
        self.childDatabase = tk.StringVar()
        self.childFileLabel = None
        self.childFilePath = None
        self.childFileRows = []
        self.childCategories = {}
        self.temporaryConnection = None
        self.childValues = (
            *self.databaseChoices, self.MANUAL_SPLIT,
            self.CATEGORY_SPLIT, self.CATEGORY_EXPENSE_MONTH,
            self.IMPORT_CLIPBOARD,
            self.SELECT_DATABASE)
        active = next(
            (name for name, database in self.databaseChoices.items()
             if database is connection), next(iter(self.databaseChoices)))
        self.parentDatabase.set(active)
        childNames = [name for name, database in self.databaseChoices.items()
                      if database is not connection]
        if childNames: self.childDatabase.set(childNames[0])
        else: self.childDatabase.set(self.MANUAL_SPLIT)
        if splitInCategories:
            self.childDatabase.set(self.CATEGORY_SPLIT)
        elif initialCategory is not None:
            self.childDatabase.set(self.CATEGORY_EXPENSE_MONTH)
        elif splitInOtherSql:
            otherChildren = [
                name for name, database in self.databaseChoices.items()
                if database is not connection]
            self.childDatabase.set(
                otherChildren[0] if otherChildren
                else self.SELECT_DATABASE)
        self.defaultFactor = tk.StringVar(value="0,5")
        self.keepParentDate = tk.BooleanVar(
            value=self.readKeepParentDate())
        self.parentCategory = tk.StringVar(value="All categories")
        self.parentCategoryPicker = ttk.Combobox(
            databaseControls, textvariable=self.parentCategory,
            width=28)
        bindCategoryPopup(
            self.parentCategoryPicker,
            lambda: getattr(self, "parentCategoryChoices", ()))
        self.parentCategoryPicker.pack(side="left", padx=(4, 0))
        self.parentCategoryPicker.bind(
            "<<ComboboxSelected>>", self.filterParentMovements)
        ttk.Checkbutton(
            databaseControls, text="Keep parent date",
            variable=self.keepParentDate,
            command=self.saveKeepParentDate).pack(
                side="left", padx=(10, 0))
        ttk.Button(databaseControls, text="Split...",
                   command=self.useSelectedParents).pack(
            side="left", padx=(12, 0))
        ttk.Button(databaseControls, text="Undo split",
                   command=self.undo).pack(side="left", padx=(6, 0))
        ttk.Button(databaseControls, text="Select all",
                   command=self.selectAllParents).pack(
                       side="left", padx=(6, 0))

        return frame, databaseControls

    def buildSplitChildControls(
            self, frame, tableFrame, initialCategory, initialMonth,
            splitInCategories):
        tableFrame.columnconfigure(0, weight=1)
        tableFrame.rowconfigure(0, weight=1)
        childActions = createResponsiveToolbar(frame, before=tableFrame)
        self.childPicker = ttk.Combobox(
            childActions, textvariable=self.childDatabase,
            values=self.childValues, state="readonly", width=28)
        self.childPicker.pack(side="left")
        self.childPicker.bind("<<ComboboxSelected>>", self.changeChildDatabase)
        self.splitCategories = []
        self.splitCategoryLimits = {}
        self.useMonthChild = tk.BooleanVar(value=initialMonth is not None)
        self.monthChildControls = ttk.Frame(childActions)
        ttk.Radiobutton(
            self.monthChildControls, text="All child dates",
            variable=self.useMonthChild, value=False,
            command=self.recalculate).pack(side="left")
        ttk.Radiobutton(
            self.monthChildControls, text="Use month child (30 days)",
            variable=self.useMonthChild, value=True,
            command=self.recalculate).pack(side="left", padx=(8, 0))
        if initialMonth is not None:
            self.monthChildControls.pack(
                side="left", padx=(8, 0))
        self.categoryExpenseControls = ttk.Frame(childActions)
        ttk.Label(
            self.categoryExpenseControls, text="Category:").pack(side="left")
        self.categoryExpenseCategory = tk.StringVar(
            value=initialCategory or "")
        self.categoryExpensePicker = ttk.Combobox(
            self.categoryExpenseControls,
            textvariable=self.categoryExpenseCategory, width=24)
        self.categoryExpensePicker.pack(side="left", padx=(4, 8))
        bindCategoryPopup(
            self.categoryExpensePicker,
            lambda: getattr(self, "categoryExpenseChoices", ()))
        ttk.Label(
            self.categoryExpenseControls, text="Target:").pack(side="left")
        self.categoryExpenseTarget = tk.StringVar()
        ttk.Entry(
            self.categoryExpenseControls,
            textvariable=self.categoryExpenseTarget, width=10).pack(
                side="left", padx=(4, 0))
        self.categorySplitControls = ttk.Frame(childActions)
        ttk.Button(
            self.categorySplitControls, text="Categories...",
            command=self.openCategorySplitChoices).pack(side="left")
        self.categorySplitEditors = ttk.Frame(
            self.categorySplitControls)
        self.categorySplitEditors.pack(side="left", padx=(6, 0))
        self.doNotUseButton = ttk.Button(
            childActions, text="Do not use selected",
            command=self.removeSelectedDetail)
        self.doNotUseButton.pack(side="left", padx=(8, 0))
        self.childTitle = tk.StringVar(value=" |  To add: 0")
        self.table.tag_configure("assigned", background="#ddf3dd")
        self.table.tag_configure("skipped", background="#eeeeee")
        self.tableFilter = TableFilter(frame, self.table)
        self.tableFilter.showCompactSummary(childActions)
        ttk.Label(childActions, textvariable=self.childTitle).pack(
            side="left", padx=(4, 0))
        ttk.Button(
            childActions, text="New categories: 0",
            command=self.reviewNewCategories).pack(side="left", padx=(6, 0))
        self.newCategoryButton = childActions.winfo_children()[-1]
        self.tableFilter.controls.pack_forget()
        self.tableFilter.showSelectionSummary()
        self.table.bind("<Button-1>", self.clickSplitCell, add="+")
        self.table.bind("<Button-3>", self.inspectChild)
        self.table.bind("<Double-Button-1>", self.editSplitFactor, add="+")
        self.table.bind("<Double-Button-1>", self.editSplitValue, add="+")
        self.factorEditor = ttk.Entry(self.table, width=7)
        self.factorEditor.bind("<Return>", self.moveSplitFactor)
        self.factorEditor.bind("<Tab>", self.moveSplitFactor)
        self.factorEditor.bind("<KP_Enter>", self.moveSplitFactor)
        self.factorEditor.bind("<Escape>", self.cancelSplitFactor)
        self.factorEditItem = None
        self.refreshParentTable()
        self.changeChildDatabase()
        if splitInCategories:
            self.categorySplitAfter = self.window.after_idle(
                self.openCategorySplitChoicesFromMenu)

    def finishSplitView(self, frame, splitInCategories):
        footer = ttk.Frame(frame)
        footer.pack(fill="x")
        ttk.Button(
            footer, text="Accept",
            command=self.apply).pack(side="right")
        ttk.Button(
            footer, text="Close", command=self.close).pack(
                side="right", padx=(0, 6))
        ttk.Checkbutton(
            footer, text="Create new database",
            variable=self.createNewDatabase).pack(
                side="right", padx=(0, 10))
