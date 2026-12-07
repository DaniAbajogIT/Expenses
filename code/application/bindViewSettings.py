class BindViewSettingsMixin:
    def bind(self, name, variable, valid):
        binding = {"name": name, "variable": variable, "default": variable.get(),
                   "valid": valid, "previous": variable.get()}
        self.bindings.append(binding)

        def changed(*_):
            if self.loading: return
            value = variable.get()
            if not valid(value):
                messagebox.showerror("Settings", f"Invalid value for {name}.",
                                     parent=self.application.window)
                saved = False
            else:
                saved = self.save(name, value)
            if not saved:
                self.loading = True
                try: variable.set(binding["previous"])
                finally: self.loading = False
                return
            binding["previous"] = value

        variable.trace_add("write", changed)

    def bindTable(self, name, tableFilter, saveSort=True):
        defaultColumns = tuple(tableFilter.table["displaycolumns"])
        self.tables[name] = (tableFilter, saveSort, defaultColumns)
        state = {"text": ""}
        def changed(*_):
            if self.loading: return
            text = tableFilter.text.get()
            if self.save(f"{name}Text", text):
                state["text"] = text
            else:
                self.loading = True
                try: tableFilter.text.set(state["text"])
                finally: self.loading = False
        trace = tableFilter.text.trace_add("write", changed)
        def forget(event):
            if event.widget is tableFilter.table and self.tables.get(name, (None,))[0] is tableFilter:
                self.tables.pop(name, None)
                tableFilter.text.trace_remove("write", trace)
        tableFilter.table.bind("<Destroy>", forget, add="+")
        tableFilter.viewTextState = state
        tableFilter.saveViewColumns = lambda columns: self.save(f"{name}Columns", list(columns))
        tableFilter.saveViewFilters = lambda filters: self.save(
            f"{name}Filters", {column: [sorted(selected) if selected is not None else None, start, end]
                               for column, (selected, start, end) in filters.items()})
        if saveSort:
            tableFilter.saveViewSort = lambda column, descending: self.save(
                f"{name}Sort", [column, descending])
        self.loadTable(name)

    def loadTable(self, name):
        tableFilter, saveSort, defaultColumns = self.tables[name]
        columns = tuple(tableFilter.table["columns"])
        text = self.read(f"{name}Text", "", lambda value: isinstance(value, str))
        filters = self.read(f"{name}Filters", {}, lambda value: validFilters(value, columns))
        tableFilter.columnFilters = {
            column: (set(selected) if selected is not None else None, start, end)
            for column, (selected, start, end) in filters.items()}
        tableFilter.viewTextState["text"] = text
        wasLoading = self.loading
        self.loading = True
        try: tableFilter.text.set(text)
        finally: self.loading = wasLoading
        selected = self.read(
            f"{name}Columns", None if defaultColumns == ("#all",) else list(defaultColumns),
            lambda value: value is None or isinstance(value, list) and bool(value)
            and all(isinstance(column, str) and column in columns for column in value)
            and len(set(value)) == len(value))
        tableFilter.table.configure(displaycolumns=selected if selected is not None else ("#all",))
        tableFilter.fitted = False
        if saveSort:
            order = self.read(
                f"{name}Sort", None,
                lambda value: value is None or isinstance(value, list) and len(value) == 2
                and value[0] in columns and type(value[1]) is bool)
            tableFilter.sortColumn = order[0] if order else None
            tableFilter.descending = order[1] if order else False

    def bindMaterial(self, projectId, view):
        name = f"materials{projectId}"
        self.bindTable(name, view.tableFilter, False)
        view.saveViewOrder = lambda value: self.save(f"{name}Order", value)
        self.loadMaterial(projectId, view)

    def loadMaterial(self, projectId, view):
        name = f"materials{projectId}"
        order = self.read(f"{name}Order", "ByTime", lambda value: value in ("ByTime", "ByStatus"))
        view.orderChoice.set(f"Order{order}")
        view.appliedOrder = order
        view.refresh()

    def bindDynamic(self, view):
        tableFilter = view.tableFilter
        self.bind("dynamicText", tableFilter.text, lambda value: isinstance(value, str))
        tableFilter.saveViewSort = lambda column, descending: self.save(
            "dynamicSort", [column, tableFilter.titles[column], descending])
        tableFilter.saveViewFilters = lambda filters: self.save(
            "dynamicFilters", {
                column: [tableFilter.titles[column],
                         [sorted(selected) if selected is not None else None, start, end]]
                for column, (selected, start, end) in filters.items()})

        def restore():
            columns = tuple(tableFilter.table["columns"])
            order = self.read(
                "dynamicSort", None,
                lambda value: value is None or isinstance(value, list) and len(value) == 3
                and isinstance(value[0], str) and isinstance(value[1], str) and type(value[2]) is bool)
            filters = self.read(
                "dynamicFilters", {},
                lambda value: isinstance(value, dict) and all(
                    isinstance(column, str) and isinstance(entry, list) and len(entry) == 2
                    and isinstance(entry[0], str) and validFilters({column: entry[1]}, (column,))
                    for column, entry in value.items()))
            matches = lambda column, title: column in columns and tableFilter.table.heading(column, "text") == title
            tableFilter.sortColumn = order[0] if order and matches(order[0], order[1]) else None
            tableFilter.descending = order[2] if tableFilter.sortColumn else False
            tableFilter.columnFilters = {
                column: (set(parts[0]) if parts[0] is not None else None, parts[1], parts[2])
                for column, (title, parts) in filters.items() if matches(column, title)}
        view.restoreViewFilters = restore
