import re
import sqlite3
from tkinter import colorchooser, messagebox, ttk


class ManageApplicationTabMenusMixin:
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
        if row is not None and re.fullmatch(
                r"#[0-9a-fA-F]{6}", row[0]):
            return row[0]
        return {
            "movements": "#3D7EA6",
            "monthly": "#5D8A66",
            "budgets": "#B57A2D",
            "concepts": "#8C6BB1",
            "projects": "#A267AC",
            "tickets": "#2E86AB",
            "products": "#2E86AB",
            "suppliers": "#2E86AB",
        }.get(self.tableTabKey(tab), "#A267AC")

    def applyTableTabColor(self, tab):
        if not hasattr(self, "tableTabMarkers"):
            self.tableTabMarkers = {}
        from initializeExpenseInterface import createTabMarker
        key = self.tableTabKey(str(tab))
        color = self.tableTabColor(str(tab))
        marker = createTabMarker(
            self.tabs, color)
        paired = self.pairedTableTabs(str(tab))
        for notebook, notebookTab in paired:
            if str(notebookTab) not in notebook.tabs(): continue
            self.tableTabMarkers[str(notebookTab)] = marker
            notebook.tab(
                notebookTab, image=marker, compound="left")
        self.applyTableBackground(key, color)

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

    def applyTableBackground(self, key, color):
        from filterTable import stripeRows
        style = ttk.Style(self.window)
        styleName = f"Expenses{re.sub('[^0-9A-Za-z]', '', key)}.Treeview"
        style.configure(
            styleName, fieldbackground=color, background=color)
        for tab in self.tabs.tabs():
            if self.tableTabKey(str(tab)) != key: continue
            frame = self.tabs.nametowidget(tab)
            for widget in frame.winfo_children():
                for child in (widget, *widget.winfo_children()):
                    if isinstance(child, ttk.Treeview):
                        child.configure(style=styleName)
                        stripeRows(child)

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
