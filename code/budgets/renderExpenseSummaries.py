def updateExpenseCategoriesAction(self, reportedMovements=None):
    error = self.monthlyChart.error
    refundSetting = self.cardRefundsOffsetExpenses.get()
    try:
        if error: raise ValueError(error)
        _, availableCategories = expenseCategoryTotals(
            self.categoryReportMovements(self.movements),
            self.categories, self.categoryMerges, refundSetting,
            self.monthStartDay)
        visibleMovements = (
            self.reportMovements(self.movements)
            if reportedMovements is None else reportedMovements)
        rows, categories = expenseCategoryTotals(
            self.categoryReportMovements(visibleMovements),
            self.categories, self.categoryMerges,
            refundSetting, self.monthStartDay)
        budgetCategories = {
            self.categoryMerges.get(category, category)
            for category, _ in self.categoryBudgets if category in self.categoryNames}
        budgetMonths = [month for month, _, _ in self.monthlyChart.rows]
        ranges = {}
        for month in {month for month, _ in rows}.union(budgetMonths):
            start, end = monthKeyRange(month, self.monthStartDay)
            ranges[month] = (start, end, frozenset())
        budgetLimits = calculateCategoryBudgets(
            ranges, list(set(categories).union(budgetCategories)), self.categoryMerges, self.budgetPeriods,
            self.categoryBudgets, *self.period, monthStartDay=self.monthStartDay)
    except ValueError as failure:
        self.expenseCategoryChart.budgetLimits = {}
        self.expenseCategoryChart.budgetCategories = []
        self.expenseCategoryChart.budgetMonths = []
        self.expenseCategoryChart.setRows([], [], error=str(failure))
        self.updateMonthlyDetail()
        return
    self.expenseCategoryChart.disabledCategories = set(self.disabledExpenseCategories)
    self.expenseCategoryChart.budgetLimits = budgetLimits
    self.expenseCategoryChart.budgetCategories = sorted(budgetCategories, key=str.casefold)
    self.expenseCategoryChart.budgetMonths = budgetMonths
    fullMonthIncome = fullMonthIncomeByMonth(
        self.monthlyChart.rows, self.monthStartDay)
    self.expenseCategoryChart.setRows(
        rows, categories, categoryColors=self.categoryColors,
        availableCategories=availableCategories,
        categoryTypes=self.categoryTypes,
        categoryMerges=self.categoryMerges,
        monthIncome=fullMonthIncome)
    self.updateMonthlyDetail()


def updateMonthlyDetailAction(self):
    available = {row[0] for row in self.monthlyChart.rows}
    if not self.monthlyChart.error:
        self.selectedMonths.intersection_update(available)
        for chart in (self.monthlyChart.chart, self.expenseCategoryChart.chart):
            updateMonthChecks(chart, self.selectedMonths)
    rows, categoryRows, ranges, budgetLimits = [], [], {}, {}
    fullMonthIncome = {}
    error = self.monthlyChart.error
    categoryError = self.expenseCategoryChart.error
    names = []
    if not error and not categoryError:
        try:
            movements = self.reportedMovements
            categoryMovements = self.categoryReportMovements(movements)
            activeCategories = set(self.expenseCategoryChart.activeCategories)
            if self.expenseCategoryChart.supercategoryMode.get():
                categoryOrder = (
                    self.expenseCategoryChart.categoryOrder
                    or self.categoryNames)
                names = [
                    category for category in categoryOrder
                    if category in activeCategories]
            else:
                names = [
                    category for category
                    in self.expenseCategoryChart.legendCategories()
                    if category in activeCategories]
            rows, categoryRows, ranges = groupDynamicPeriods(
                movements, categoryMovements, self.categories, self.categoryMerges,
                self.cardRefundsOffsetExpenses.get(),
                self.selectedMonths, self.period[0],
                self.monthlyTable.groupUnit.get(),
                self.monthlyTable.groupCount, self.monthStartDay)
            budgetNames = list(dict.fromkeys(names + [
                category for category in self.expenseCategoryChart.budgetCategories
                if category not in self.disabledExpenseCategories]))
            budgetLimits = calculateCategoryBudgets(
                ranges, budgetNames, self.categoryMerges, self.budgetPeriods,
                self.categoryBudgets, *self.period, monthStartDay=self.monthStartDay)
            fullMonthIncome = fullMonthIncomeByMonth(
                self.monthlyChart.rows, self.monthStartDay)
            incomeByMonth = {
                month: fullMonthIncome.get(month, income)
                for month, income, _ in rows}
            for month, _ in supercategoryRows(
                    categoryRows, self.categoryTypes,
                    self.categoryMerges, incomeByMonth):
                income = incomeByMonth.get(month, 0)
                for name in SUPERCATEGORIES:
                    budgetLimits[(month, name)] = (
                        income * SUPER_RATES[name] / 100)
        except ValueError as failure:
            error = str(failure)
    self.monthlyTable.setDynamicData(
        rows, categoryRows, names,
        ranges, error=error, categoryError=categoryError,
        budgetLimits=budgetLimits,
        categoryTypes=self.categoryTypes,
        categoryMerges=self.categoryMerges,
        fullMonthIncome=fullMonthIncome)
    if self.movementScopeActive: renderMovementTableAction(self)
