class SelectExpenseMovementsMixin:
    def selectMonthlyMonth(self, month):
        self.selectedMonths.clear()
        self.selectedMonths.add(month)
        self.updateSelectedMonths()

    def selectMonthlyMonths(self, month):
        if not self.selectedMonths: self.selectedMonths.add(month)
        elif month not in self.selectedMonths: self.selectedMonths.add(month)
        self.updateSelectedMonths()

    def toggleMonthlyMonth(self, month):
        if month in self.selectedMonths: self.selectedMonths.remove(month)
        else: self.selectedMonths.add(month)
        self.updateSelectedMonths()

    def selectAllMonthlyMonths(self):
        self.selectedMonths.clear()
        self.updateSelectedMonths()

    def updateSelectedMonths(self):
        for chart in (self.monthlyChart.chart, self.expenseCategoryChart.chart):
            updateMonthChecks(chart, self.selectedMonths)
        self.updateMonthlyDetail()
        self.loadAvailableConcepts()
        self.tabs.select(self.monthlyFrame)
        self.updateSummary()

    def selectMonthlyCategory(self, month, label, categories, chartLabel=""):
        self.selectMonthlyMovements(month, "Gasto", label, categories, chartLabel)

    def selectTableCategoryMovements(self, month, label, categories):
        targets = set()
        for category in categories:
            if category in ("Fix", "Variable", "Saved"):
                targets.update(
                    name for name, categoryType
                    in self.categoryTypes.items()
                    if categoryType == category)
            else:
                targets.update(
                    name for name in self.categoryNames
                    if self.categoryMerges.get(name, name) == category)
                if category is None or category not in self.categoryNames:
                    targets.add(category)
        group = self.monthlyTable.groupRanges.get(month)
        if group is None:
            self.selectMonthlyMovements(month, "Gasto", label, targets)
        else:
            start, end, months = group
            self.selectMonthlyMovements(None, "Gasto", label, targets,
                                        dateRange=(start, end), scopeMonths=months)

    def selectLegendCategoryMovements(self, label, categories):
        self.selectMonthlyMovements(None, "Gasto", label, categories)

    def selectGeneralCategoryMovements(self, label, categories):
        self.selectMonthlyMovements(None, None, label, categories)

    def selectGeneralLegendMovements(self, kind):
        movementType = {"income": "Ingreso", "expenses": "Gasto", "profit": None}[kind]
        self.selectMonthlyMovements(None, movementType, kind.title())

    def selectMonthMovements(self, month):
        self.selectMonthlyMovements(month, None, "All movements")

    def selectMonthlyMovements(self, month, movementType, label, categories=None, chartLabel="",
                               dateRange=None, scopeMonths=None, allDates=False):
        if not self.finishMovementAmountEdit() or not self.finishMovementConceptEdit() or not self.finishMovementCategoryEdit():
            return
        self.selectedMonth = month
        self.movementScopeRange = dateRange
        self.movementScopeMonths = scopeMonths
        self.movementScopeAllDates = allDates
        self.movementScopeActive = True
        self.monthMovementType = movementType
        self.monthMovementCategories = categories
        self.monthMovementLabel = label
        self.monthMovementChartLabel = chartLabel
        self.updateMonthlyDetail()
        self.tabs.select(self.listFrame)
        self.updateSummary()

    def showAllMovements(self):
        if not self.finishMovementAmountEdit() or not self.finishMovementConceptEdit() or not self.finishMovementCategoryEdit():
            return
        if not self.viewSettings.saveMany({"movementsFilters": {}, "movementsText": ""}):
            return
        self.movementScopeActive = False
        self.selectedMonth = None
        self.movementScopeRange = None
        self.movementScopeMonths = None
        self.movementScopeAllDates = False
        self.monthMovementType = None
        self.monthMovementCategories = None
        self.monthMovementLabel = ""
        self.monthMovementChartLabel = ""
        self.tableFilter.columnFilters.clear()
        self.tableFilter.text.set("")
        renderMovementTableAction(self)
        self.updateSummary()
