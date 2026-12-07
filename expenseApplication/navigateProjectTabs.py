class NavigateProjectTabsMixin:
    def projectsTabName(self):
        row = self.connection.execute(
            "SELECT value FROM app_settings "
            "WHERE key = 'projects_tab_name'").fetchone()
        return (
            row[0].strip()
            if row is not None and row[0].strip()
            else "Projects")

    def changeProjectsTabName(self):
        current = self.projectsTabName()
        name = simpledialog.askstring(
            "Change Projects tab name",
            "Projects tab name:",
            initialvalue=current, parent=self.window)
        if name is None: return
        name = " ".join(name.split())
        if not name:
            messagebox.showwarning(
                "Change Projects tab name",
                "Enter a tab name.",
                parent=self.window)
            return
        before = self.connection.total_changes
        with self.connection:
            self.connection.execute(
                "INSERT INTO app_settings (key, value) "
                "VALUES ('projects_tab_name', ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value "
                "WHERE app_settings.value != excluded.value",
                (name,))
        if hasattr(self, "editViewChangeCount"):
            self.editViewChangeCount += (
                self.connection.total_changes - before)
        self.monthlyTabs.tab(
            self.projectChart, text=name)
        self.tabs.tab(
            self.projectsFrame, text=name)
        self.chartHeader.schedule()

    def openProjectMaterial(
            self, projectId, materialId=None, activate=True):
        from showProjectMaterials import ProjectMaterialsView
        project = self.connection.execute(
            "SELECT name FROM projects WHERE id = ?",
            (projectId,)).fetchone()
        if project is None: return
        tabName = NavigateApplicationMixin.projectTabName(
            self, projectId, project[0])
        if not hasattr(self, "projectMaterialTabs"):
            self.projectMaterialTabs = {}
        self.openProjectChart(
            projectId, tabName, activate)
        opened = self.projectMaterialTabs.get(projectId)
        if opened is not None:
            frame, view = opened
            if str(frame) in self.tabs.tabs():
                if activate: self.tabs.select(frame)
                view.refresh()
                view.selectMaterial(materialId)
                return
        frame = ttk.Frame(self.tabs)
        view = ProjectMaterialsView(
            frame, self.connection, projectId, self.refresh,
            onOpenTickets=lambda materialId: self.openProjectTickets(
                projectId, materialId))
        frame.tabControls = view.tabControls
        view.tableFilter.onChange = self.updateSummary
        if hasattr(self, "viewSettings"):
            self.viewSettings.bindMaterial(projectId, view)
        view.pack(fill="both", expand=True)
        self.projectMaterialTabs[projectId] = (frame, view)
        self.projectChartTabs[projectId][0].refresh()
        position = (
            self.tabs.index(self.ticketsFrame)
            if str(self.ticketsFrame) in self.tabs.tabs()
            else "end")
        self.tabs.insert(
            position, frame, text=tabName,
            image=self.projectTabMarker, compound="left")
        self.applyTableTabColor(frame)
        self.saveOpenProjectTabs()
        if activate: self.tabs.select(frame)
        view.selectMaterial(materialId)

    def openProjectChart(
            self, projectId, name, activate=False):
        from showProjectCharts import ProjectDetailChartView
        if not hasattr(self, "projectChartTabs"):
            self.projectChartTabs = {}
        opened = self.projectChartTabs.get(projectId)
        if (opened is not None
                and str(opened[0]) in self.monthlyTabs.tabs()):
            name = NavigateApplicationMixin.projectTabName(
                self, projectId, name)
            self.monthlyTabs.tab(
                opened[0], text=name)
            self.chartHeader.schedule()
            if activate: self.monthlyTabs.select(opened[0])
            return
        chart = ProjectDetailChartView(
            self.monthlyTabs, self.connection, projectId,
            stacked=self.projectChart.stacked,
            compactX=self.projectChart.compactX,
            proportional=self.projectChart.proportional,
            onOpenTickets=lambda materialId: self.openProjectTickets(projectId, materialId),
            onOpenGroup=lambda identifiers: self.openGroupedProjectTickets(projectId, identifiers),
            groupSmall=self.projectChart.groupSmall,
            groupPercentage=self.projectChart.groupPercentage,
            chartHeader=self.chartHeader,
            getMaterialOrder=lambda: (
                self.projectMaterialTabs[projectId][1].appliedOrder
                if projectId in self.projectMaterialTabs else "ByTime"))
        position = min(
            self.monthlyTabs.index(catalogChart)
            for catalogChart in self.catalogCharts.values())
        self.monthlyTabs.insert(
            position, chart, text=name,
            image=self.projectTabMarker, compound="left")
        self.projectChartTabs[projectId] = (chart, chart)
        self.chartHeader.schedule()
        if activate: self.monthlyTabs.select(chart)

    def projectTabName(self, projectId, fallback=None):
        row = self.connection.execute(
            "SELECT value FROM app_settings WHERE key = ?",
            (f"project_tab_name_{projectId}",)).fetchone()
        if row is not None and row[0].strip():
            return row[0]
        if fallback is not None:
            return fallback
        row = self.connection.execute(
            "SELECT name FROM projects WHERE id = ?",
            (projectId,)).fetchone()
        return row[0] if row else f"Project #{projectId}"

    def changeProjectTabName(self, projectId):
        current = self.projectTabName(projectId)
        name = simpledialog.askstring(
            "Change project tab name",
            "Project tab name:",
            initialvalue=current, parent=self.window)
        if name is None: return
        name = " ".join(name.split())
        if not name:
            messagebox.showwarning(
                "Change project tab name",
                "Enter a project tab name.",
                parent=self.window)
            return
        before = self.connection.total_changes
        with self.connection:
            if self.connection.execute(
                    "UPDATE projects SET name = ? WHERE id = ?",
                    (name, projectId)).rowcount != 1:
                messagebox.showerror(
                    "Change project name",
                    "The project no longer exists.",
                    parent=self.window)
                return
            self.connection.execute(
                "INSERT INTO app_settings (key, value) "
                "VALUES (?, ?) ON CONFLICT(key) DO UPDATE "
                "SET value = excluded.value "
                "WHERE app_settings.value != excluded.value",
                (f"project_tab_name_{projectId}", name))
        if hasattr(self, "editViewChangeCount"):
            self.editViewChangeCount += (
                self.connection.total_changes - before)
        NavigateApplicationMixin.applyProjectTabName(
            self, projectId, name)
        if hasattr(self, "projectBudgets"):
            self.projectBudgets.refresh()
        self.refresh()

    def applyProjectTabName(self, projectId, name):
        material = getattr(
            self, "projectMaterialTabs", {}).get(projectId)
        if material is not None and str(
                material[0]) in self.tabs.tabs():
            self.tabs.tab(material[0], text=name)
        chart = getattr(
            self, "projectChartTabs", {}).get(projectId)
        if chart is not None and str(
                chart[0]) in self.monthlyTabs.tabs():
            self.monthlyTabs.tab(chart[0], text=name)
            self.chartHeader.schedule()

    def closeProjectMaterial(self, projectId):
        opened = getattr(
            self, "projectMaterialTabs", {}).pop(projectId, None)
        if opened is not None:
            frame, _ = opened
            self.tabs.forget(frame)
            frame.destroy()
        openedChart = getattr(
            self, "projectChartTabs", {}).pop(projectId, None)
        if openedChart is not None:
            chart, _ = openedChart
            self.monthlyTabs.forget(chart)
            chart.destroy()
            self.chartHeader.schedule()
        self.saveOpenProjectTabs()

    def saveOpenProjectTabs(self):
        from projectTickets.reorderProjectTabs import projectTabIds
        identifiers = ",".join(
            str(identifier) for identifier in projectTabIds(self, self.tabs))
        before = self.connection.total_changes
        with self.connection:
            self.connection.execute(
                "INSERT INTO app_settings (key, value) "
                "VALUES ('open_project_tabs', ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value "
                "WHERE app_settings.value != excluded.value",
                (identifiers,))
        if hasattr(self, "editViewChangeCount"):
            self.editViewChangeCount += self.connection.total_changes - before

    def restoreOpenProjectTabs(self):
        row = self.connection.execute(
            "SELECT value FROM app_settings "
            "WHERE key = 'open_project_tabs'").fetchone()
        if row is None: return
        identifiers = [
            int(value) for value in row[0].split(",")
            if value.isdigit()]
        for identifier in identifiers:
            self.openProjectMaterial(identifier, activate=False)
