def buildCategoryEditors(self):
    self.newCategoryEntry = ttk.Entry(self.availableConcepts, textvariable=self.newConcept)
    self.newCategoryEntry.bind("<Return>", self.moveNewCategoryEdit)
    self.newCategoryEntry.bind("<KP_Enter>", self.moveNewCategoryEdit)
    self.newCategoryEntry.bind("<Tab>", self.moveNewCategoryEdit)
    self.newCategoryEntry.bind("<FocusOut>", self.finishNewCategory)
    self.newCategoryEntry.bind("<Escape>", self.cancelNewCategory)
    self.renameCategoryValue = tk.StringVar()
    self.renameCategoryEntry = ttk.Entry(self.availableConcepts, textvariable=self.renameCategoryValue)
    self.renameCategoryEntry.bind("<Return>", self.moveRenameCategoryEdit)
    self.renameCategoryEntry.bind("<KP_Enter>", self.moveRenameCategoryEdit)
    self.renameCategoryEntry.bind("<Tab>", self.moveRenameCategoryEdit)
    self.renameCategoryEntry.bind("<FocusOut>", self.finishRenameCategory)
    self.renameCategoryEntry.bind("<Escape>", self.cancelRenameCategory)
    self.renameCategoryName = None
    self.renameCategoryItem = None
    self.budgetValue = tk.StringVar()
    self.budgetEdit = None
    self.budgetEditor = ttk.Entry(self.availableConcepts, textvariable=self.budgetValue)
    self.budgetEditor.bind("<Return>", self.moveCategoryBudgetEdit)
    self.budgetEditor.bind("<KP_Enter>", self.moveCategoryBudgetEdit)
    self.budgetEditor.bind("<Tab>", self.moveCategoryBudgetEdit)
    self.budgetEditor.bind("<FocusOut>", self.finishCategoryBudget)
    self.budgetEditor.bind("<Escape>", self.cancelCategoryBudget)
    self.categoryTypeValue = tk.StringVar()
    self.categoryTypeEdit = None
    self.categoryTypeEditor = ttk.Combobox(
        self.availableConcepts,
        textvariable=self.categoryTypeValue,
        values=("Fix", "Variable", "Saved"),
        state="normal")
    bindCategoryPopup(
        self.categoryTypeEditor,
        lambda: ("Fix", "Variable", "Saved"))
    self.categoryTypeEditor.bind(
        "<Return>", self.moveCategoryTypeEdit)
    self.categoryTypeEditor.bind(
        "<KP_Enter>", self.moveCategoryTypeEdit)
    self.categoryTypeEditor.bind(
        "<Tab>", self.moveCategoryTypeEdit)
    bindPopupReturn(
        self.categoryTypeEditor, self.moveCategoryTypeEdit)
    self.categoryTypeEditor.bind(
        "<<ComboboxSelected>>", self.finishCategoryType)
    self.categoryTypeEditor.bind(
        "<FocusOut>", self.finishCategoryTypeFocus)
    self.categoryTypeEditor.bind(
        "<Escape>", self.cancelCategoryType)
    self.categoryMergeValue = tk.StringVar()
    self.categoryMergeEdit = None
    self.categoryMergeEditor = ttk.Combobox(
        self.availableConcepts,
        textvariable=self.categoryMergeValue,
        state="normal")
    bindCategoryPopup(
        self.categoryMergeEditor,
        lambda: tuple(self.categoryMergeChoices(
            self.categoryMergeEdit[1]
            if self.categoryMergeEdit else "")))
    self.categoryMergeEditor.bind(
        "<Return>", self.moveCategoryMergeEdit)
    self.categoryMergeEditor.bind(
        "<KP_Enter>", self.moveCategoryMergeEdit)
    self.categoryMergeEditor.bind(
        "<Tab>", self.moveCategoryMergeEdit)
    bindPopupReturn(
        self.categoryMergeEditor, self.moveCategoryMergeEdit)
    self.categoryMergeEditor.bind(
        "<<ComboboxSelected>>", self.finishCategoryMerge)
    self.categoryMergeEditor.bind(
        "<FocusOut>", self.finishCategoryMergeFocus)
    self.categoryMergeEditor.bind(
        "<Escape>", self.cancelCategoryMerge)
    self.availableConcepts.bind("<Button-1>", self.editNewCategory, add="+")


def bindCategoryTableActions(self, conceptsListFrame):
    self.availableConcepts.bind("<Button-1>", self.startCategoryDrag, add="+")
    self.availableConcepts.bind("<B1-Motion>", self.dragCategory, add="+")
    self.availableConcepts.bind("<ButtonRelease-1>", self.finishCategoryDrag, add="+")
    self.availableConcepts.bind("<Double-Button-1>", self.editCategoryDetails, add="+")
    self.availableConcepts.bind("<<Paste>>", self.pasteAvailableCategories)
    self.categoryMenu = tk.Menu(self.availableConcepts, tearoff=False)
    self.categoryMenu.add_command(
        label="Check movements", command=self.checkCategoryMovements)
    self.categoryMenu.add_separator()
    self.categoryMenu.add_command(
        label="Add Budget...", command=self.addBudgetPeriod)
    self.categoryMenu.add_separator()
    self.categoryMenu.add_command(label="Merge into...", command=self.mergeCategory)
    self.categoryMenu.add_command(label="Unmerge", command=self.unmergeCategory)
    self.categoryMenu.add_separator()
    self.categoryMenu.add_command(label="Delete", command=self.deleteCategory)
    self.availableConcepts.bind("<Button-3>", self.showCategoryMenu)
    conceptsListScroll = ttk.Scrollbar(conceptsListFrame, orient="vertical", command=self.availableConcepts.yview)
    conceptsHorizontalScroll = ttk.Scrollbar(
        conceptsListFrame, orient="horizontal",
        command=self.availableConcepts.xview)
    self.availableConcepts.configure(
        yscrollcommand=conceptsListScroll.set,
        xscrollcommand=conceptsHorizontalScroll.set)
    self.availableConcepts.grid(row=0, column=0, sticky="nsew")
    conceptsListScroll.grid(row=0, column=1, sticky="ns")
    conceptsHorizontalScroll.grid(row=1, column=0, sticky="ew")
    conceptsListFrame.rowconfigure(0, weight=1)
    conceptsListFrame.columnconfigure(0, weight=1)


def bindCategorySummaryActions(self):
    self.tableFilter.onChange = lambda: (self.updateMovementTotal(), self.updateSummary())
    self.duplicatesTable.tableFilter.onChange = self.updateSummary
    for tableFilter, before in (
            (self.conceptsFilter, self.conceptsFilter.onChange),
            (self.availableConceptsFilter, None),
            (self.monthlyTable.tableFilter, self.monthlyTable.tableFilter.onChange),
            (self.projectBudgets.tableFilter, self.projectBudgets.tableFilter.onChange),
            (self.ticketsView.tableFilter, self.ticketsView.tableFilter.onChange),
            (self.productsView.tableFilter, self.productsView.tableFilter.onChange),
            (self.suppliersView.tableFilter, self.suppliersView.tableFilter.onChange)):
        tableFilter.onChange = lambda before=before, owner=tableFilter: (
            before() if before is not None else None, self.updateSummary())
