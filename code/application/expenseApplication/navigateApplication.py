from expenseApplication.navigateProjectTabs import NavigateProjectTabsMixin
from expenseApplication.manageApplicationTabMenus import ManageApplicationTabMenusMixin
from tkinter import simpledialog


class NavigateApplicationMixin(NavigateProjectTabsMixin, ManageApplicationTabMenusMixin):
    def toggleMovementForm(self):
        if self.movementWindow is not None and self.movementWindow.winfo_exists():
            self.movementWindow.lift()
            self.movementWindow.focus_set()
            return
        self.movementWindow = tk.Toplevel(self.window)
        self.movementWindow.title("New movement")
        self.movementWindow.transient(self.window)
        self.movementWindow.geometry("900x150")
        self.movementWindow.minsize(760, 130)
        self.movementWindow.resizable(True, True)
        scheduleToolWindowPlacement(self.movementWindow)
        self.movementWindow.protocol("WM_DELETE_WINDOW", self.closeMovementForm)
        self.movementForm = ttk.Frame(self.movementWindow, padding=12)
        self.movementForm.pack(fill="both", expand=True)
        for column, (title, variable, width) in enumerate((
            ("Date (YYYY-MM-DD)", self.movementDate, 16),
            ("Type", self.movementType, 20),
            ("Description", self.description, 28),
            ("Amount (€)", self.amount, 14),
        )):
            ttk.Label(self.movementForm, text=title).grid(row=0, column=column, sticky="w", padx=4)
            if variable is self.movementType:
                field = ttk.Combobox(self.movementForm, textvariable=variable, values=[movementLabels[kind] for kind in movementTypes], state="readonly", width=width)
            else:
                field = ttk.Entry(self.movementForm, textvariable=variable, width=width)
            field.grid(row=1, column=column, sticky="ew", padx=4, pady=(4, 0))
        self.movementForm.columnconfigure(2, weight=1)
        ttk.Button(self.movementForm, text="Add", command=self.addMovement).grid(row=1, column=4, padx=4, pady=(4, 0))
        self.movementWindow.bind("<Escape>", lambda event: self.closeMovementForm())

    def closeMovementForm(self):
        if self.movementWindow is not None:
            self.movementWindow.destroy()
            self.movementWindow = None
            self.movementForm = None

    def selectLinkedTab(self, event):
        notebook = event.widget
        try:
            tab = notebook.tabs()[notebook.index(f"@{event.x},{event.y}")]
        except tk.TclError:
            return
        if tab != notebook.select(): return
        if notebook is self.tabs and tab == str(self.ticketsFrame):
            self.ticketsView.showAllMovementTickets()
            return
        if (notebook is self.monthlyTabs
                and tab == str(self.catalogCharts["Tickets"])):
            self.ticketsView.showAllMovementTickets()
            self.tabs.select(self.ticketsFrame)
            return
        if notebook is self.tabs and tab == str(self.monthlyFrame):
            self.monthlyTabs.select(self.expenseCategoryChart)
        elif notebook is self.monthlyTabs and tab == str(self.expenseCategoryChart):
            self.tabs.select(self.monthlyFrame)

    def changeTab(self, event=None):
        tab = self.tabs.select()
        workspace = self.tabWorkspace
        if (workspace is not None
                and workspace.databaseApplications.get(
                    workspace.databaseTabs.select()) is self):
            workspace.activeApplicationTab = self.tabs.index(tab)
        for frame, view, chart in self.catalogChartViews:
            if tab != str(frame): continue
            if frame is self.ticketsFrame:
                view.showAllMovementTickets()
            else:
                view.refresh()
            chart.refresh()
            self.monthlyTabs.select(chart)
            self.updateSummary()
            return
        if tab == str(self.monthlyFrame):
            self.monthlyTabs.select(self.expenseCategoryChart)
        elif tab == str(self.projectsFrame):
            self.projectBudgets.refresh()
            self.monthlyTabs.select(self.projectChart)
        elif hasattr(self, "projectMaterialTabs"):
            materialView = next((
                view for frame, view in self.projectMaterialTabs.values()
                if str(frame) == tab), None)
            if materialView is not None:
                materialView.refresh()
                projectId = next(
                    identifier for identifier, (frame, view)
                    in self.projectMaterialTabs.items()
                    if view is materialView)
                openedChart = getattr(
                    self, "projectChartTabs", {}).get(projectId)
                if openedChart is not None:
                    self.monthlyTabs.select(openedChart[0])
        self.updateSummary()

    def refreshDuplicates(self):
        if not hasattr(self, "reportedMovements"): return
        groups = findDuplicateGroups(
            self.allMovements if getattr(self, "duplicatesAllDates", False)
            else self.reportedMovements)
        accepted = getAcceptedDuplicates(self.connection)
        showDuplicateGroups(
            self.duplicatesTable, groups, accepted, self.showAccepted.get(),
            self.categories, self.activeDateDescending, self.movementConcepts)
        self.updateSummary()

    def changeChartTab(self, event):
        self.lastChartTab = self.monthlyTabs.select()
        for frame, view, chart in self.catalogChartViews:
            if self.lastChartTab != str(chart): continue
            chart.refresh()
            self.tabs.select(frame)
            self.updateSummary()
            return
        if self.lastChartTab == str(self.expenseCategoryChart):
            self.tabs.select(self.monthlyFrame)
        elif self.lastChartTab == str(self.projectChart):
            self.projectChart.refresh()
            self.tabs.select(self.projectsFrame)
        detailProject = next((
            (projectId, chart)
            for projectId, (chart, _) in getattr(
                self, "projectChartTabs", {}).items()
            if str(chart) == self.lastChartTab), None)
        if detailProject is not None:
            projectId, detailChart = detailProject
            detailChart.refresh()
            materialTab = getattr(
                self, "projectMaterialTabs", {}).get(projectId)
            if materialTab is not None and str(
                    materialTab[0]) in self.tabs.tabs():
                self.tabs.select(materialTab[0])
        self.updateSummary()
















