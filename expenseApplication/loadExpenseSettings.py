class ManageExpenseSettingsMixinLoadexpensesettings:
    def readMonthStartDay(self):
        from monthlyPeriod import normalizeMonthStartDay
        row = self.connection.execute(
            "SELECT value FROM app_settings "
            "WHERE key = 'month_start_day'").fetchone()
        return normalizeMonthStartDay(row[0] if row else 1)

    def readTableVisualization(self):
        defaults = {
            "alternateRows": ("1", True),
            "categoryText": ("1", True),
            "categoryCells": ("0", True),
            "borders": ("1", True),
            "autoFitColumns": ("auto", False),
        }
        stored = dict(self.connection.execute(
            "SELECT substr(key, 14), value FROM app_settings WHERE key LIKE 'table_visual_%'"))
        result = {}
        for name, (default, boolean) in defaults.items():
            value = stored.get(name, default)
            result[name] = value == "1" if boolean else (value if value in ("auto", "on", "off") else "auto")
        return result

    def readDisabledSetting(self, key):
        row = self.connection.execute(
            "SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
        if row is None: return set()
        try:
            values = json.loads(row[0])
            return set(values) if isinstance(values, list) and all(isinstance(value, str) for value in values) else set()
        except (TypeError, ValueError):
            return set()

    def readJsonSetting(self, key, default):
        row = self.connection.execute(
            "SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
        if row is None: return default
        try:
            value = json.loads(row[0])
            return value if isinstance(value, type(default)) else default
        except (TypeError, ValueError):
            return default

    def loadTableVisualization(self):
        visualization = self.readTableVisualization()
        self.tableAlternateRows.set(visualization["alternateRows"])
        self.tableCategoryText.set(visualization["categoryText"])
        self.tableCategoryCells.set(visualization["categoryCells"])
        self.tableBorders.set(visualization["borders"])
        self.tableAutoFitColumns.set(visualization["autoFitColumns"])
        self.configureTableVisualization()

    def loadDisabledLegendFilters(self):
        self.disabledExpenseCategories = self.readDisabledSetting("disabled_expense_categories")
        self.disabledSummaryKinds = self.readDisabledSetting("disabled_summary_kinds")
        self.expenseCategoryChart.disabledCategories = set(self.disabledExpenseCategories)
        self.monthlyChart.setDisabledKinds(self.disabledSummaryKinds)
        self.monthlyTable.setDisabledSummaryKinds(self.disabledSummaryKinds)

    def loadRefundSetting(self):
        row = self.connection.execute(
            "SELECT value FROM app_settings WHERE key = 'card_refunds_offset_expenses'").fetchone()
        self.cardRefundsOffsetExpenses.set(row is not None and row[0] == "1")

    def loadMonthStartSetting(self):
        self.monthStartDay = self.readMonthStartDay()
