class ManageApplicationTabMenusMixin:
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
                label="Change name...",
                command=self.changeProjectsTabName)
            menu.post(event.x_root, event.y_root)
            return "break"
        projectId = next((
            identifier
            for identifier, (frame, _) in
            getattr(self, "projectMaterialTabs", {}).items()
            if str(frame) == tab), None)
        if projectId is None: return
        menu = tk.Menu(self.tabs, tearoff=False)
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
                label="Change name...",
                command=self.changeProjectsTabName)
            menu.post(event.x_root, event.y_root)
            return "break"
        projectId = next((
            identifier
            for identifier, (chart, _) in
            getattr(self, "projectChartTabs", {}).items()
            if str(chart) == tab), None)
        if projectId is None: return
        menu = tk.Menu(self.monthlyTabs, tearoff=False)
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
