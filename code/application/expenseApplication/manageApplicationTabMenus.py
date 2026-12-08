import re
import sqlite3
from tkinter import colorchooser, messagebox, ttk


class ManageApplicationTabMenusMixin:
    def changeColorMode(self, mode):
        if mode not in ("none", "user"):
            raise ValueError("Invalid color mode.")
        with self.connection:
            self.connection.execute(
                "INSERT INTO app_settings (key, value) "
                "VALUES ('view_color_mode', ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (mode,))
        self.colorMode.set(mode)
        self.applyColorMode()

    def applyColorMode(self, applyTableColors=True):
        userColors = self.colorMode.get() == "user"
        categoryColors = dict(self.connection.execute(
            "SELECT name, color FROM concepts"))
        self.categoryColors = categoryColors
        self.expenseCategoryChart.setRows(
            self.expenseCategoryChart.rows,
            self.expenseCategoryChart.categories,
            categoryColors=categoryColors)
        colors = {
            "income": "#399a64",
            "expenses": "#d45d5d",
            "profit": "#4875c1"}
        if userColors:
            colors.update(dict(self.connection.execute(
                "SELECT substr(key, 15), value FROM app_settings "
                "WHERE key LIKE 'general_color_%'")))
        self.monthlyChart.setLegendColors(colors)
        self.updateSummary()
        if applyTableColors: self.applyTableTabColors()

    def editAllColors(self):
        window = tk.Toplevel(self.window)
        configureToolWindow(
            window, "Edit all colors", "720x440")
        frame = ttk.Frame(window, padding=16)
        frame.pack(fill="both", expand=True)
        ttk.Label(
            frame,
            text="Choose which colors to update:",
            font=("TkDefaultFont", 10, "bold")).pack(anchor="w")
        selected = {
            "charts": tk.BooleanVar(value=True),
            "tabs": tk.BooleanVar(value=True)}
        for key, title in (
                ("charts", "General chart colors"),
                ("tabs", "Table and chart tab colors")):
            ttk.Checkbutton(
                frame, text=title,
                variable=selected[key]).pack(anchor="w", pady=3)
        color = tk.StringVar(value="#2468ac")
        preview = tk.Frame(
            frame, background=color.get(), width=48, height=28,
            highlightthickness=1, highlightbackground="#777777")
        preview.pack(anchor="w", pady=(12, 4))
        ttk.Label(
            frame, textvariable=color).pack(anchor="w")

        def chooseColor():
            chosen = colorchooser.askcolor(
                color=color.get(),
                title="Choose color for all selected items",
                parent=window)[1]
            if chosen is None: return
            color.set(chosen)
            preview.configure(background=chosen)

        actions = ttk.Frame(frame)
        actions.pack(fill="x", pady=(18, 0))
        ttk.Button(
            actions, text="Choose color...",
            command=chooseColor).pack(side="left")
        ttk.Button(
            actions, text="Apply",
            command=lambda: self.applyAllColors(
                color.get(),
                selected["charts"].get(),
                selected["tabs"].get(),
                window)).pack(side="left", padx=(8, 0))
        ttk.Button(
            actions, text="Default colors",
            command=lambda: self.applyDefaultColors(
                selected["charts"].get(),
                selected["tabs"].get(),
                window)).pack(side="left", padx=(8, 0))
        ttk.Button(
            actions, text="No color",
            command=lambda: self.applyNoColors(
                selected["charts"].get(),
                selected["tabs"].get(),
                window)).pack(side="left", padx=(8, 0))
        ttk.Button(
            actions, text="Close",
            command=window.destroy).pack(side="right")
        return window

    def applyAllColors(
            self, color, charts, tabs, parent=None):
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
            messagebox.showerror(
                "Colors", "Choose a valid color.",
                parent=parent or self.window)
            return False
        if not tabs:
            messagebox.showinfo(
                "Colors",
                "Select table and chart tab colors. "
                "Income, Expense and Profit keep their individual colors.",
                parent=parent or self.window)
            return False
        _, tabKeys = self.allColorKeys()
        return self.saveAllColorGroups(
            {},
            {key: color for key in tabKeys},
            parent)

    def applyDefaultColors(
            self, charts, tabs, parent=None):
        if not charts and not tabs:
            messagebox.showinfo(
                "Colors", "Select at least one color group.",
                parent=parent or self.window)
            return False
        from showExpenseCategories import categoryColor
        from showMonthlySummary import SUMMARY_COLORS
        chartKeys, tabKeys = self.allColorKeys()
        chartColors = {
            key: SUMMARY_COLORS.get(key, categoryColor(index))
            for index, key in enumerate(chartKeys)} if charts else {}
        tabColors = {}
        if tabs:
            defaults = self.defaultTableTabColors()
            tabColors = {
                key: ("default-none" if key in ("movements", "monthly") else
                      defaults.get(key, categoryColor(index + len(defaults))))
                for index, key in enumerate(sorted(tabKeys))}
        return self.saveAllColorGroups(
            chartColors, tabColors, parent)

    def applyNoColors(
            self, charts, tabs, parent=None):
        if not charts and not tabs:
            messagebox.showinfo(
                "Colors", "Select at least one color group.",
                parent=parent or self.window)
            return False
        from showMonthlySummary import SUMMARY_COLORS
        chartKeys, tabKeys = self.allColorKeys()
        return self.saveAllColorGroups(
            ({key: SUMMARY_COLORS.get(key, "#4875c1")
              for key in chartKeys} if charts else {}),
            ({key: "none" for key in tabKeys} if tabs else {}),
            parent)

    def allColorKeys(self):
        chartKeys = tuple(self.monthlyChart.legendColors)
        tabKeys = {
            row[0][16:]
            for row in self.connection.execute(
                "SELECT key FROM app_settings "
                "WHERE key LIKE 'table_tab_color_%'")}
        for notebook in (self.tabs, self.monthlyTabs):
            tabKeys.update(
                self.tableTabKey(tab) for tab in notebook.tabs())
        return chartKeys, tabKeys

    def saveAllColorGroups(
            self, chartColors, tabColors, parent=None):
        before = self.connection.total_changes
        try:
            with self.connection:
                if chartColors:
                    self.connection.executemany(
                        "INSERT INTO app_settings (key, value) "
                        "VALUES (?, ?) ON CONFLICT(key) "
                        "DO UPDATE SET value = excluded.value",
                        ((f"general_color_{key}", color)
                         for key, color in chartColors.items()))
                if tabColors:
                    self.connection.executemany(
                        "INSERT INTO app_settings (key, value) "
                        "VALUES (?, ?) ON CONFLICT(key) "
                        "DO UPDATE SET value = excluded.value",
                        ((f"table_tab_color_{key}", color)
                         for key, color in tabColors.items()))
        except sqlite3.Error as error:
            messagebox.showerror(
                "Colors", f"Cannot save colors: {error}",
                parent=parent or self.window)
            return False
        if chartColors:
            self.monthlyChart.setLegendColors(chartColors)
            self.updateSummary()
        self.applyColorMode(applyTableColors=bool(tabColors))
        if hasattr(self, "editViewChangeCount"):
            self.editViewChangeCount += (
                self.connection.total_changes - before)
        if parent is not None: parent.destroy()
        return True

    def tableTabKey(self, tab):
        fixed = {
            str(self.listFrame): "movements",
            str(self.monthlyFrame): "monthly",
            str(self.conceptsFrame): "budgets",
            str(self.uniqueFrame): "concepts",
            str(self.projectsFrame): "projects",
            str(self.ticketsFrame): "tickets",
            str(self.productsFrame): "products",
            str(self.suppliersFrame): "suppliers",
        }
        if tab in fixed: return fixed[tab]
        chartKeys = {
            str(chart): key
            for key, chart in getattr(
                self, "catalogCharts", {}).items()}
        if str(tab) == str(self.projectChart):
            return "projects"
        if str(tab) in chartKeys:
            return chartKeys[str(tab)].casefold()
        return next((
            f"project_{identifier}"
            for identifier, (frame, _) in getattr(
                self, "projectMaterialTabs", {}).items()
            if str(frame) == tab), next((
                f"project_{identifier}"
                for identifier, (chart, _) in getattr(
                    self, "projectChartTabs", {}).items()
                if str(chart) == tab), tab))

    def tableTabColor(self, tab):
        row = self.connection.execute(
            "SELECT value FROM app_settings WHERE key = ?",
            (f"table_tab_color_{self.tableTabKey(tab)}",)).fetchone()
        if row is not None and row[0] in ("none", "default-none"):
            return self.defaultTableTabColors().get(
                self.tableTabKey(tab), "#A267AC")
        if row is not None and re.fullmatch(
                r"#[0-9a-fA-F]{6}", row[0]):
            return row[0]
        return self.defaultTableTabColors().get(
            self.tableTabKey(tab), "#A267AC")

    def defaultTableTabColors(self):
        return {
            "movements": "#3D7EA6",
            "monthly": "#5D8A66",
            "budgets": "#B57A2D",
            "concepts": "#8C6BB1",
            "projects": "#A267AC",
            "tickets": "#2E86AB",
            "products": "#C96F5D",
            "suppliers": "#408F84",
        }

    def applyTableTabColor(self, tab):
        if not hasattr(self, "tableTabMarkers"):
            self.tableTabMarkers = {}
        from initializeExpenseInterface import createTabMarker
        key = self.tableTabKey(str(tab))
        color = self.tableTabColor(str(tab))
        row = self.connection.execute(
            "SELECT value FROM app_settings WHERE key = ?",
            (f"table_tab_color_{key}",)).fetchone()
        storedColor = row[0] if row is not None else None
        globalNoColor = self.colorMode.get() == "none"
        markerColor = (
            self.noColorTabMarkerColor(key)
            if globalNoColor or storedColor == "none" else color)
        marker = (
            createTabMarker(self.tabs, markerColor)
            if markerColor else None)
        paired = self.pairedTableTabs(str(tab))
        for notebook, notebookTab in paired:
            if str(notebookTab) not in notebook.tabs(): continue
            if marker is None:
                self.tableTabMarkers.pop(str(notebookTab), None)
                notebook.tab(notebookTab, image="", compound="left")
            else:
                self.tableTabMarkers[str(notebookTab)] = marker
                notebook.tab(
                    notebookTab, image=marker, compound="left")
        noColor = (
            globalNoColor
            or storedColor in ("none", "default-none")
            or (row is None and key in ("movements", "monthly")))
        self.applyTableBackground(
            key, None if noColor else color, globalNoColor)

    def noColorTabMarkerColor(self, key):
        if key == "projects" or key.startswith("project_"):
            return "#A267AC"
        if key in ("tickets", "products", "suppliers"):
            return "#2E86AB"
        return None

    def pairedTableTabs(self, tab):
        key = self.tableTabKey(tab)
        paired = []
        for lower in self.tabs.tabs():
            if self.tableTabKey(str(lower)) == key:
                paired.append((self.tabs, lower))
        for upper in self.monthlyTabs.tabs():
            if self.tableTabKey(str(upper)) == key:
                paired.append((self.monthlyTabs, upper))
        return paired

    def applyTableBackground(
            self, key, color, hideCategoryColors=False):
        from filterTable import stripeRows
        style = ttk.Style(self.window)
        styleName = f"Expenses{re.sub('[^0-9A-Za-z]', '', key)}.Treeview"
        background = self.transparentTableColor(color) if color else "white"
        style.configure(
            styleName, fieldbackground=background,
            background=background, foreground="black")
        for tab in self.tabs.tabs():
            if self.tableTabKey(str(tab)) != key: continue
            frame = self.tabs.nametowidget(tab)
            for widget in frame.winfo_children():
                for child in (widget, *widget.winfo_children()):
                    if isinstance(child, ttk.Treeview):
                        child._noCategoryColors = hideCategoryColors
                        child._noColorBackground = color is None
                        child.configure(style=styleName)
                        stripeRows(child)
        self.applyCategoryRowColors()

    def transparentTableColor(self, color, opacity=0.14):
        red, green, blue = (
            int(color[index:index + 2], 16)
            for index in (1, 3, 5))
        return "#{:02X}{:02X}{:02X}".format(*(
            round(channel * opacity + 255 * (1 - opacity))
            for channel in (red, green, blue)))

    def applyTableTabColors(self):
        for tab in self.tabs.tabs():
            self.applyTableTabColor(tab)

    def editTableTabColor(self, tab):
        color = colorchooser.askcolor(
            color=self.tableTabColor(tab),
            title="Edit tab color", parent=self.window)[1]
        if color is None: return
        before = self.connection.total_changes
        try:
            with self.connection:
                self.connection.execute(
                    "INSERT INTO app_settings (key, value) "
                    "VALUES (?, ?) ON CONFLICT(key) DO UPDATE "
                    "SET value = excluded.value "
                    "WHERE app_settings.value != excluded.value",
                    (f"table_tab_color_{self.tableTabKey(tab)}", color))
        except sqlite3.Error as error:
            messagebox.showerror(
                "Tab color", f"Cannot save tab color: {error}",
                parent=self.window)
            return
        if hasattr(self, "editViewChangeCount"):
            self.editViewChangeCount += (
                self.connection.total_changes - before)
        self.applyTableTabColor(tab)
        self.applyColorMode()

    def changeProjectTabNameAt(self, event, chart=False):
        notebook = self.monthlyTabs if chart else self.tabs
        try:
            index = notebook.index(f"@{event.x},{event.y}")
        except tk.TclError:
            return
        tab = notebook.tabs()[index]
        entries = (
            getattr(self, "projectChartTabs", {})
            if chart
            else getattr(self, "projectMaterialTabs", {}))
        if tab == str(
                self.projectChart if chart else self.projectsFrame):
            self.changeProjectsTabName()
            return "break"
        projectId = next((
            identifier for identifier, (widget, _)
            in entries.items() if str(widget) == tab), None)
        if projectId is not None:
            self.changeProjectTabName(projectId)
            return "break"

    def openTabMenu(self, event):
        try:
            index = self.tabs.index(
                f"@{event.x},{event.y}")
        except tk.TclError:
            return
        tab = self.tabs.tabs()[index]
        if tab == str(self.projectsFrame):
            menu = tk.Menu(self.tabs, tearoff=False)
            menu.add_command(
                label="Edit color...",
                command=lambda: self.editTableTabColor(tab))
            menu.add_separator()
            menu.add_command(
                label="Change name...",
                command=self.changeProjectsTabName)
            menu.post(event.x_root, event.y_root)
            return "break"
        projectId = next((
            identifier
            for identifier, (frame, _) in
            getattr(self, "projectMaterialTabs", {}).items()
            if str(frame) == tab), None)
        menu = tk.Menu(self.tabs, tearoff=False)
        menu.add_command(
            label="Edit color...",
            command=lambda: self.editTableTabColor(tab))
        menu.add_separator()
        if projectId is None:
            menu.post(event.x_root, event.y_root)
            return "break"
        menu.add_command(
            label="Change name...",
            command=lambda: self.changeProjectTabName(projectId))
        menu.add_command(
            label="Close project tab",
            command=lambda: self.closeProjectMaterial(projectId))
        menu.post(event.x_root, event.y_root)
        return "break"

    def openChartTabMenu(self, event):
        try:
            index = self.monthlyTabs.index(
                f"@{event.x},{event.y}")
        except tk.TclError:
            return
        tab = self.monthlyTabs.tabs()[index]
        if tab == str(self.projectChart):
            menu = tk.Menu(self.monthlyTabs, tearoff=False)
            menu.add_command(
                label="Edit color...",
                command=lambda: self.editTableTabColor(tab))
            menu.add_separator()
            menu.add_command(
                label="Change name...",
                command=self.changeProjectsTabName)
            menu.post(event.x_root, event.y_root)
            return "break"
        projectId = next((
            identifier
            for identifier, (chart, _) in
            getattr(self, "projectChartTabs", {}).items()
            if str(chart) == tab), None)
        if projectId is None and tab not in {
                str(chart) for chart in self.catalogCharts.values()}: return
        menu = tk.Menu(self.monthlyTabs, tearoff=False)
        menu.add_command(
            label="Edit color...",
            command=lambda: self.editTableTabColor(tab))
        if projectId is None:
            menu.post(event.x_root, event.y_root)
            return "break"
        menu.add_separator()
        menu.add_command(
            label="Change name...",
            command=lambda: self.changeProjectTabName(projectId))
        menu.add_command(
            label="Close project tabs",
            command=lambda: self.closeProjectMaterial(projectId))
        menu.post(event.x_root, event.y_root)
        return "break"

    def openProjectTickets(self, projectId, materialId=None):
        if self.ticketsView.showProjectTickets(projectId, materialId) is False: return
        self.tabs.select(self.ticketsFrame)

    def openGroupedProjectTickets(self, projectId, identifiers):
        from manageTickets import ticketRows
        from projectTickets import loadProjectTicketScope
        tickets = {ticket.identifier: ticket for ticket in ticketRows(self.connection)}
        itemIds = set()
        for identifier in identifiers:
            scope = loadProjectTicketScope(
                self.connection, tickets, projectId if projectId is not None else identifier,
                identifier if projectId is not None else None)
            if scope is not None:
                itemIds.update(item.identifier for item in scope.items if item.identifier is not None)
        self.openCatalogChartItems("Materials" if projectId is not None else "Projects", "Varios", itemIds)

    def openSupplierTickets(self, supplier, kind):
        self.tabs.select(self.ticketsFrame)
        self.ticketsView.showSupplierTickets(supplier, kind)

    def selectCatalogChartEntry(self, kind, identifier, name, itemIds):
        table = "products" if kind == "Products" else "suppliers"
        if identifier is not None and self.connection.execute(
                f"SELECT 1 FROM {table} WHERE id = ?", (identifier,)).fetchone():
            self.openReferenceRecord("product" if kind == "Products" else "supplier", identifier)
        else:
            self.openCatalogChartItems(kind, name, itemIds)

    def openCatalogChartItems(self, kind, name, itemIds):
        if not self.ticketsView.showChartItems(f"{kind}: {name}", itemIds): return
        self.tabs.select(self.ticketsFrame)

    def openReferenceRecord(self, kind, identifier):
        if kind == "product":
            self.productsView.refresh()
            self.tabs.select(self.productsFrame)
            item = str(identifier)
            table = self.productsView.table
        elif kind == "supplier":
            self.suppliersView.refresh()
            self.tabs.select(self.suppliersFrame)
            item = str(identifier)
            table = self.suppliersView.table
        elif kind == "project":
            self.openProjectMaterial(identifier)
            return
        else:
            return
        if table.exists(item):
            table.selection_set(item)
            table.focus(item)
            table.see(item)
