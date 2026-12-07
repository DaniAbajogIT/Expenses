class BuildCategoryMappingTablesMixin:
    def buildMappingNotebook(self, frame):
        notebook = ttk.Notebook(frame)
        notebook.pack(fill="both", expand=True)
        tableFrame = ttk.Frame(notebook, padding=(0, 4, 0, 0))
        tableFrame.pack(fill="both", expand=True)
        notebook.add(tableFrame, text="Mappings")
        conflictFrame = ttk.Frame(notebook, padding=(0, 4, 0, 0))
        notebook.add(conflictFrame, text="Conflicts")
        ttk.Label(
            conflictFrame,
            text="A / B means multiple categories in one database. "
            "Double-click a category to apply one choice to all "
            "matching concepts in that database.").grid(
                row=0, column=0, columnspan=2, sticky="w", pady=(0, 4))
        return tableFrame, conflictFrame

    def buildMappingTable(self, frame, controls, tableFrame):
        self.table = ttk.Treeview(
            tableFrame, columns=("concept", "category"), show="headings",
            selectmode="extended")
        self.table.heading("concept", text="Concept")
        self.table.heading("category", text="Category")
        self.table.column("concept", width=650)
        self.table.column("category", width=220)
        vertical = ttk.Scrollbar(
            tableFrame, orient="vertical", command=self.table.yview)
        horizontal = ttk.Scrollbar(
            tableFrame, orient="horizontal", command=self.table.xview)
        self.table.configure(
            yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self.table.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        tableFrame.rowconfigure(0, weight=1)
        tableFrame.columnconfigure(0, weight=1)
        self.tableFilter = TableFilter(frame, self.table)
        self.tableFilter.controls.pack_forget()
        self.tableFilter.showCompactSummary(controls, "Mappings")

    def buildConflictTable(self, frame, conflictFrame):
        self.conflictTable = ttk.Treeview(
            conflictFrame,
            columns=(
                "concept",
                *(f"source{index}"
                  for index in range(len(self.databaseChoices)))),
            show="headings")
        self.conflictTable.heading("concept", text="Concept")
        self.conflictTable.column("concept", width=360)
        for index, (database, connection) in enumerate(
                self.databaseChoices):
            column = f"source{index}"
            self.conflictTable.heading(
                column, text=f"Category ({database})")
            self.conflictTable.column(column, width=190)
        conflictVertical = ttk.Scrollbar(
            conflictFrame, orient="vertical",
            command=self.conflictTable.yview)
        conflictHorizontal = ttk.Scrollbar(
            conflictFrame, orient="horizontal",
            command=self.conflictTable.xview)
        self.conflictTable.configure(
            yscrollcommand=conflictVertical.set,
            xscrollcommand=conflictHorizontal.set)
        self.conflictTable.grid(
            row=1, column=0, sticky="nsew")
        conflictVertical.grid(row=1, column=1, sticky="ns")
        conflictHorizontal.grid(row=2, column=0, sticky="ew")
        conflictFrame.rowconfigure(1, weight=1)
        conflictFrame.columnconfigure(0, weight=1)
        self.conflictFilter = TableFilter(frame, self.conflictTable)
        self.conflictFilter.controls.pack_forget()
        self.conflictTable.bind(
            "<Double-Button-1>", self.editConflict)
        self.conflictEditor = ttk.Combobox(self.conflictTable)
        self.conflictEditorValues = ()
        bindCategoryPopup(
            self.conflictEditor, lambda: self.conflictEditorValues)
        self.conflictEditor.bind(
            "<<ComboboxSelected>>", self.saveConflictEdit)
        self.conflictEditor.bind(
            "<Return>", self.moveConflictEdit)
        self.conflictEditor.bind("<KP_Enter>", self.moveConflictEdit)
        self.conflictEditor.bind("<Tab>", self.moveConflictEdit)
        bindPopupReturn(self.conflictEditor, self.moveConflictEdit)
        self.conflictEditor.bind(
            "<Escape>", self.cancelConflictEdit)
        self.conflictEditSession = None

    def buildMappingActions(self, frame):
        actions = ttk.Frame(frame)
        actions.pack(fill="x", pady=(8, 0))
        ttk.Button(
            actions, text="Close",
            command=self.closeView).pack(side="right")
