class ImportViewPrepareimportpreview:
    def createPreview(self):
        ttk.Label(self.frame, textvariable=self.status).pack(anchor="w", pady=8)
        mapping = ttk.LabelFrame(self.frame, text="Table columns", padding=8)
        mapping.pack(fill="x", pady=(0, 8))
        mappingControls = createResponsiveToolbar(mapping)
        self.fields = {}
        for key, title in (("date", "Date"), ("description", "Description"), ("amount", "Amount"), ("account", "Account (optional)")):
            column = ttk.Frame(mappingControls)
            column.pack(side="left", padx=4)
            ttk.Label(column, text=title).pack(anchor="w")
            field = ttk.Combobox(column, state="readonly", width=20)
            field.pack(fill="x")
            self.fields[key] = field
        previewFrame = ttk.Frame(self.frame)
        self.table = ttk.Treeview(previewFrame, show="headings", selectmode="extended")
        self.tableFilter = TableFilter(self.frame, self.table, responsiveControls=True)
        self.tableFilter.dateColumn = lambda: str(self.fields["date"].current() - 1)
        self.tableFilter.amountColumn = lambda: str(self.fields["amount"].current() - 1)
        self.fields["date"].bind("<<ComboboxSelected>>", self.updateDatePreview)
        self.fields["amount"].bind(
            "<<ComboboxSelected>>", self.selectImportCandidates)
        vertical = ttk.Scrollbar(previewFrame, orient="vertical", command=self.table.yview)
        horizontal = ttk.Scrollbar(previewFrame, orient="horizontal", command=self.table.xview)
        self.table.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self.table.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        previewFrame.columnconfigure(0, weight=1)
        previewFrame.rowconfigure(0, weight=1)
        summary = self.tableFilter.showSummary(self.frame)
        ttk.Button(self.tableFilter.controls, text="Select all",
                   command=self.selectAll).pack(side="left", padx=(6, 0))
        self.tableFilter.showCompactSummary(self.tableFilter.controls)
        buttons = ttk.Frame(self.frame)
        buttons.pack(side="bottom", fill="x", pady=(8, 0), before=summary)
        self.importButton = ttk.Button(buttons, text="Import", command=self.importSelected)
        self.importButton.pack(side="right")
        previewFrame.pack(fill="both", expand=True)

    def showRows(self, rows, headerIndex, hasHeaders=True):
        if not rows: raise ValueError("The table contains no data.")
        if headerIndex < 0 or headerIndex >= len(rows): raise ValueError("The header row is outside the table.")
        width = max(len(row) for row in rows[headerIndex:])
        if width == 0: raise ValueError("The table contains no columns.")
        columns = tuple(str(index) for index in range(width))
        self.tableFilter.clear()
        self.tableFilter.columnFilters.clear()
        self.tableFilter.fitted = False
        self.table.configure(displaycolumns="#all")
        self.table.configure(columns=columns)
        titles = []
        dataStart = headerIndex + 1 if hasHeaders else headerIndex
        for index, column in enumerate(columns):
            title = str(rows[headerIndex][index]) if hasHeaders and index < len(rows[headerIndex]) and rows[headerIndex][index] else f"Column {index + 1}"
            titles.append(title)
            self.table.heading(column, text=title)
        self.rows = [row for row in rows[dataStart:] if any(str(value).strip() for value in row)]
        self.rowNumbers = [index + 1 for index, row in enumerate(rows) if index >= dataStart and any(str(value).strip() for value in row)]
        options = [f"{index + 1}: {title}" for index, title in enumerate(titles)]
        detected = detectColumns(titles, self.rows)
        for key in columnNames:
            field = self.fields[key]
            field.configure(values=["(Do not import)"] + options)
            field.current(detected.get(key, -1) + 1)
        displayRows = self.displayRows()
        sizeColumnsToContents(self.table, titles, displayRows)
        for index, row in enumerate(displayRows):
            self.table.insert("", "end", iid=str(index), values=row)
        dateColumn = self.tableFilter.dateColumn()
        self.tableFilter.sortColumn = dateColumn if dateColumn in columns else None
        self.tableFilter.descending = self.dateDescending
        self.sortedDateColumn = self.tableFilter.sortColumn
        self.tableFilter.load()
        self.selectImportCandidates()
        self.tableFilter.updateSummary()

    def displayRows(self):
        dateColumn = self.fields["date"].current() - 1
        self.invalidDates = 0
        result = []
        for row in self.rows:
            values = list(row)
            if dateColumn >= 0:
                if dateColumn >= len(values):
                    self.invalidDates += 1
                else:
                    try:
                        values[dateColumn] = parseBankDate(str(values[dateColumn]))
                    except ValueError:
                        self.invalidDates += 1
            for index, value in enumerate(values):
                text = str(value)
                if not any(mark in text for mark in ("EUR", "eur", "€")): continue
                try:
                    values[index] = formatAmount(parseBankAmount(text))
                except ValueError:
                    continue
            result.append(values)
        return result

    def updateDatePreview(self, event=None):
        rows = self.displayRows()
        for index, row in enumerate(rows):
            self.table.item(str(index), values=row)
        titles = [self.tableFilter.titles[column] for column in self.table["columns"]]
        sizeColumnsToContents(self.table, titles, rows)
        self.tableFilter.fitted = False
        dateColumn = self.tableFilter.dateColumn()
        if self.tableFilter.sortColumn == self.sortedDateColumn:
            self.tableFilter.sortColumn = dateColumn if dateColumn in self.table["columns"] else None
        self.sortedDateColumn = dateColumn if dateColumn in self.table["columns"] else None
        if self.tableFilter.sortColumn is None: self.tableFilter.apply()
        else: self.tableFilter.sort(self.tableFilter.sortColumn, self.tableFilter.descending)
        self.tableFilter.fitWhenMapped()
        self.status.set(f"Date preview updated · {self.dateStatus()} · check the columns.")

    def dateStatus(self):
        if self.fields["date"].current() <= 0: return "date column not detected"
        return f"{self.invalidDates} invalid or missing dates"

    def selectAll(self):
        self.table.selection_set(self.table.get_children())

    def selectImportCandidates(self, event=None):
        self.table.selection_remove(
            *self.table.selection())
        amountColumn = self.fields["amount"].current() - 1
        if amountColumn < 0:
            self.selectAll()
            self.tableFilter.updateSummary()
            return
        selected = []
        for index, row in enumerate(self.rows):
            if amountColumn >= len(row): continue
            try:
                cents = parseBankAmount(str(row[amountColumn]))
            except ValueError:
                selected.append(str(index))
                continue
            if abs(cents) >= 100: selected.append(str(index))
        if selected: self.table.selection_set(*selected)
        self.tableFilter.updateSummary()
