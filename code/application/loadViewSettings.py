class LoadViewSettingsMixin:
    def load(self):
        app = self.application
        boolean = lambda value: type(value) is bool
        self.loading = True
        try:
            values = [(binding, self.read(binding["name"], binding["default"], binding["valid"]))
                      for binding in self.bindings]
            dateDescending = self.read("dateDescending", True, boolean)
            period = self.read("period", list(app.defaultViewPeriod), validPeriod)
            reduced = self.read("reducedConcepts", True, boolean)
            categoryMode = self.read(
                "categoryOrderMode", "amount", lambda value: value in ("amount", "user"))
            categoryOrder = self.read(
                "categoryUserOrder", [], lambda value: isinstance(value, list)
                and all(isinstance(name, str) and name for name in value)
                and len(set(value)) == len(value))
            categorySpendingMonths = self.read(
                "categorySpendingMonths", 3,
                lambda value: type(value) is int and 1 <= value <= 24)
            grouping = self.read("dynamicGrouping", [1, "Months"], validGrouping)
            expensePercentage = self.read("expensePercentage", "3", validPercentage)
            projectPercentage = self.read("projectPercentage", "3", validPercentage)
            axis = self.read("expenseAxisMaximum", None,
                             lambda value: value is None or type(value) is int and value > 0)
            catalogPercentages = {
                name: self.read(f"{name}Percentage", "3", validPercentage)
                for name in app.catalogCharts}
            for binding, value in values:
                binding["previous"] = value
                binding["variable"].set(value)
            app.dateDescending.set(dateDescending)
            app.activeDateDescending = dateDescending
            app.monthlyChart.dateDescending = dateDescending
            app.expenseCategoryChart.dateDescending = dateDescending
            app.monthlyTable.monthDescending = dateDescending
            app.period = tuple(period[:2])
            app.appliedPeriodInputs = tuple(period[:2])
            app.periodStart.set(period[0])
            app.periodEnd.set(period[1])
            app.appliedPeriodMonths = (
                period[2] or str(app.countPeriodMonths(
                    period[0], period[1])))
            app.periodMonths.set(app.appliedPeriodMonths)
            app.reducedConcepts.set(reduced)
            app.activeReducedConcepts = reduced
            app.categoryOrderMode = categoryMode
            app.categoryUserOrder = categoryOrder
            app.categorySpendingMonths = categorySpendingMonths
            app.categorySpendingMonthCount.set(
                str(categorySpendingMonths))
            app.categoryOrderChoice.set(
                "OrderByUser" if categoryMode == "user" else "OrderByAmount")
            app.monthlyTable.groupCount, app.monthlyTable.appliedGroupUnit = grouping
            app.monthlyTable.groupCountText.set(str(grouping[0]))
            app.monthlyTable.groupUnit.set(grouping[1])
            app.expenseCategoryChart.smallPercentage = Decimal(expensePercentage)
            app.expenseCategoryChart.smallPercentageText.set(expensePercentage)
            app.projectChart.groupPercentage.set(projectPercentage)
            app.expenseCategoryChart.axisMaximumOverride = axis
            app.expenseCategoryChart.categoryAxisMaximumOverride = axis
            if axis is not None: app.expenseCategoryChart.axisMaximumText.set(formatAmount(axis))
            for name, chart in app.catalogCharts.items():
                chart.smallPercentage = Decimal(catalogPercentages[name])
                chart.smallPercentageText.set(catalogPercentages[name])
            for name in self.tables: self.loadTable(name)
            for projectId, (_, view) in getattr(app, "projectMaterialTabs", {}).items():
                self.loadMaterial(projectId, view)
        finally:
            self.loading = False
