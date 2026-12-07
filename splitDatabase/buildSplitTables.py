class BuildSplitTablesMixin:
    def buildSplitParentTable(self, frame, databaseControls):
        parentTableFrame = ttk.Frame(frame)
        parentTableFrame.pack(fill="x", pady=(4, 8))
        self.parentTable = ttk.Treeview(
            parentTableFrame, columns=("use", "date", "concept", "category", "amount", "assigned"),
            show="headings", selectmode="extended", height=7)
        for column, title, width in (
                ("use", "Use", 50), ("date", "Date", 95),
                ("concept", "Description", 300),
                ("category", "Category", 150), ("amount", "Amount", 110),
                ("assigned", "Amount Assigned", 110)):
            self.parentTable.heading(column, text=title)
            self.parentTable.column(column, width=width)
        parentVertical = ttk.Scrollbar(
            parentTableFrame, orient="vertical", command=self.parentTable.yview)
        parentHorizontal = ttk.Scrollbar(
            parentTableFrame, orient="horizontal", command=self.parentTable.xview)
        self.parentTable.configure(
            yscrollcommand=parentVertical.set,
            xscrollcommand=parentHorizontal.set)
        self.parentTable.grid(row=0, column=0, sticky="nsew")
        parentVertical.grid(row=0, column=1, sticky="ns")
        parentHorizontal.grid(row=1, column=0, sticky="ew")
        parentTableFrame.columnconfigure(0, weight=1)
        self.parentTable.tag_configure(
            "alreadySplit", background="#fff2d6")
        self.parentTable.tag_configure(
            "assignedParent", background="#ddf3dd")
        self.parentTable.tag_configure(
            "pendingParent", background="#dcecff")
        self.parentTable.bind("<Button-1>", self.toggleParentMovement)
        self.parentTable.bind(
            "<Control-Button-1>", self.selectParentRow)
        self.parentTable.bind("<Button-3>", self.openParentActions)
        self.parentFilter = TableFilter(frame, self.parentTable)
        self.parentFilter.showCompactSummary(databaseControls)
        self.parentSummary = tk.StringVar()
        ttk.Label(databaseControls, textvariable=self.parentSummary).pack(
            side="left", padx=(8, 0))
        self.parentFilter.onChange = self.updateParentTitle
        self.parentFilter.controls.pack_forget()

    def buildSplitDetailTable(self, frame):
        self.parentFilter.showSelectionSummary()
        tableFrame = ttk.Frame(frame)
        tableFrame.pack(fill="both", expand=True, pady=8)
        self.table = ttk.Treeview(
            tableFrame, columns=("include", "parentDate", "parent", "parentCategory",
                            "parentAmount",
                            "assignedAmount", "detailDate", "detail",
                            "newCategory", "amount", "factoredAmount", "factor"),
            show="headings", selectmode="extended")
        for column, title, width in (
                ("include", "Use", 65), ("parentDate", "Date", 95),
                ("parent", "Description", 240),
                ("parentCategory", "Category", 130),
                ("parentAmount", "Amount", 105),
                ("assignedAmount", "Amount Assigned", 110),
                ("detailDate", "Date Child", 95), ("detail", "Description Child", 240),
                ("newCategory", "Category Child", 130),
                ("amount", "Amount Child", 95),
                ("factoredAmount", "Amount Factored", 110),
                ("factor", "Factor", 60)):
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

        return tableFrame
