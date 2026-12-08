class ManageExpenseSettingsMixinSaveexpensesettings:
    def saveExpenseChartLabels(self, labels):
        self.expenseChartLabels = labels
        with self.connection:
            self.connection.execute(
                "INSERT INTO app_settings (key, value) VALUES ('expense_chart_labels', ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (json.dumps(labels, ensure_ascii=False),))

    def saveDisabledSetting(self, key, values):
        with self.connection:
            self.connection.execute(
                "INSERT INTO app_settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, json.dumps(sorted(values), ensure_ascii=False)))

    def toggleExpenseCategory(self, category=None):
        if category is not None:
            if category in self.disabledExpenseCategories:
                self.disabledExpenseCategories.remove(category)
            else:
                self.disabledExpenseCategories.add(category)
        else:
            self.disabledExpenseCategories = set(self.expenseCategoryChart.disabledCategories)
        self.saveDisabledSetting("disabled_expense_categories", self.disabledExpenseCategories)
        self.refresh()

    def toggleGeneralSummaryKind(self, kind):
        if kind in self.disabledSummaryKinds: self.disabledSummaryKinds.remove(kind)
        else: self.disabledSummaryKinds.add(kind)
        self.saveDisabledSetting("disabled_summary_kinds", self.disabledSummaryKinds)
        self.monthlyChart.setDisabledKinds(self.disabledSummaryKinds)
        self.monthlyTable.setDisabledSummaryKinds(self.disabledSummaryKinds)
        self.refresh()

    def changeRefundSetting(self):
        value = self.cardRefundsOffsetExpenses.get()
        try:
            with self.connection:
                self.connection.execute(
                    "INSERT INTO app_settings (key, value) "
                    "VALUES ('card_refunds_offset_expenses', ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    ("1" if value else "0",))
        except sqlite3.Error as error:
            self.cardRefundsOffsetExpenses.set(not value)
            messagebox.showerror("Settings",
                                 f"Cannot save refund setting: {error}", parent=self.window)
            return
        self.refresh()

    def editMonthStartDay(self):
        value = simpledialog.askinteger(
            "Monthly period",
            "Start each monthly period on day (1-31):",
            parent=self.window, initialvalue=self.monthStartDay,
            minvalue=1, maxvalue=31)
        if value is None: return
        try:
            with self.connection:
                self.connection.execute(
                    "INSERT INTO app_settings (key, value) "
                    "VALUES ('month_start_day', ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (str(value),))
        except sqlite3.Error as error:
            messagebox.showerror(
                "Monthly period", str(error), parent=self.window)
            return
        self.monthStartDay = value
        self.selectedMonths.clear()
        self.refresh()

    def changeTableVisualization(self):
        position = self.settingsMenuPosition
        self.tableAlternateRows.set(True)
        values = {
            "alternateRows": True,
            "categoryText": self.tableCategoryText.get(),
            "categoryCells": self.tableCategoryCells.get(),
            "borders": self.tableBorders.get(),
            "autoFitColumns": self.tableAutoFitColumns.get(),
        }
        try:
            with self.connection:
                self.connection.executemany(
                    "INSERT INTO app_settings (key, value) VALUES (?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    ((f"table_visual_{name}", value if isinstance(value, str) else "1" if value else "0")
                     for name, value in values.items()))
        except sqlite3.Error as error:
            self.loadTableVisualization()
            messagebox.showerror("Table visualization",
                                 f"Cannot save table visualization: {error}", parent=self.window)
            if position: self.settingsMenu.after_idle(lambda: self.settingsMenu.post(*position))
            return
        self.configureTableVisualization()
        if position: self.settingsMenu.after_idle(lambda: self.settingsMenu.post(*position))
