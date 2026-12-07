class DatabaseMergeViewBuilddatabasemergeview:
    def initializeMergeView(
            self, parent, connection, onChange, databaseChoices,
            onCreateDatabase, initialSource, dateDescending):
        self.window = tk.Toplevel(parent)
        self.addDirectly = initialSource in ("file", "clipboard", "bank")
        configureToolWindow(
            self.window,
            "Add to Database" if self.addDirectly else "Merge Database")
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.connection = connection
        self.activeConnection = connection
        self.parentConnectionOwned = False
        self.onChange = onChange
        self.onCreateDatabase = onCreateDatabase
        self.dateDescending = dateDescending
        self.actions = []
        self.childCategories = []
        self.childAssignments = {}
        self.childConcepts = {}
        self.proposedCategories = {}
        self.temporaryConnection = None
        self.initialImportAfter = None
        self.databaseChoices = {}
        for index, (name, database) in enumerate(databaseChoices or [
                ("Active database", connection)], 1):
            label = name if name not in self.databaseChoices else f"{name} #{index}"
            self.databaseChoices[label] = database
        frame = ttk.Frame(self.window, padding=10)
        frame.pack(fill="both", expand=True)
        controls = createResponsiveToolbar(frame)
        actionBar = createResponsiveToolbar(frame, pady=(6, 0))
        return frame, controls, actionBar

    def buildMergeControls(self, controls, connection):
        ttk.Label(controls, text="Parent database:").pack(side="left")
        self.parentDatabase = tk.StringVar()
        parentPicker = ttk.Combobox(
            controls, textvariable=self.parentDatabase,
            values=tuple(self.databaseChoices), state="readonly", width=28)
        parentPicker.pack(side="left", padx=(4, 16))
        parentPicker.bind("<<ComboboxSelected>>", self.changeParentDatabase)
        ttk.Label(controls, text="Child database:").pack(
            side="left", padx=(0, 4))
        self.childDatabase = tk.StringVar()
        self.childPicker = ttk.Combobox(
            controls, textvariable=self.childDatabase,
            values=(*self.databaseChoices, self.IMPORT_CLIPBOARD,
                    self.SELECT_DATABASE), state="readonly", width=28)
        self.childPicker.pack(side="left")
        self.childPicker.bind("<<ComboboxSelected>>", self.changeChildDatabase)
        active = next(
            (name for name, database in self.databaseChoices.items()
             if database is connection), next(iter(self.databaseChoices)))
        self.parentDatabase.set(active)
        childNames = [name for name, database in self.databaseChoices.items()
                      if database is not connection]
        if childNames: self.childDatabase.set(childNames[0])
        return childNames

    def buildMergeTable(self, frame, actionBar):
        ttk.Button(actionBar, text="Apply Yes",
                   command=lambda: self.setApply(True)).pack(side="left")
        ttk.Button(actionBar, text="Apply No",
                   command=lambda: self.setApply(False)).pack(
                       side="left", padx=(6, 0))
        self.planSummary = tk.StringVar(value=" |  To add: 0")
        tableFrame = ttk.Frame(frame)
        tableFrame.pack(fill="both", expand=True, pady=8)
        self.table = ttk.Treeview(
            tableFrame, columns=("apply", "action", "date", "type", "description",
                            "amount", "category", "source", "match"),
            show="headings", selectmode="extended")
        for column, title, width in (
                ("apply", "Apply", 60), ("action", "Action", 125),
                ("date", "Date", 95), ("type", "Type", 90),
                ("description", "Description", 250), ("amount", "Amount", 95),
                ("category", "Category Proposed", 140),
                ("source", "Source", 120), ("match", "Reason / match", 230)):
            self.table.heading(column, text=title)
            self.table.column(column, width=width)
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
        self.table.tag_configure("add", background="#ddf3dd")
        self.table.tag_configure("already", background="#fbe1e1")
        self.tableFilter = TableFilter(frame, self.table)
        self.tableFilter.controls.pack_forget()
        self.tableFilter.showSelectionSummary()
        self.table.bind("<Double-Button-1>", self.toggleApply)
        self.tableFilter.showCompactSummary(actionBar)
        ttk.Label(actionBar, textvariable=self.planSummary).pack(
            side="left", padx=(12, 0))

    def finishMergeView(
            self, frame, initialSource, initialData, childNames):
        footer = ttk.Frame(frame)
        footer.pack(fill="x")
        ttk.Button(
            footer,
            text=("Add" if self.addDirectly else "Merge selected plan"),
                   command=self.apply).pack(side="right")
        self.window.bind("<Escape>", lambda event: self.close())
        if initialData is not None:
            self.setChildData(initialData)
        elif initialSource in ("file", "clipboard"):
            loadFile = initialSource == "file"
            self.initialImportAfter = self.window.after_idle(
                lambda: self.openInitialImport(loadFile))
        elif childNames:
            self.changeChildDatabase()

    def openInitialImport(self, loadFile):
        self.initialImportAfter = None
        if self.window.winfo_exists():
            self.openClipboardImport(loadFile=loadFile)
