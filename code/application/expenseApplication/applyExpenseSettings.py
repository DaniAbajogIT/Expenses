class ManageExpenseSettingsMixinApplyexpensesettings:
    def reportMovements(self, movements):
        result = []
        for movement in movements:
            kind = movement[2]
            rawCategory = self.movementCategory(movement[0], movement[3])
            category = self.categoryMerges.get(rawCategory, rawCategory)
            if category in self.disabledExpenseCategories: continue
            refund = self.cardRefundsOffsetExpenses.get() and isCardRefund(
                movement[3], kind, movement[5])
            if kind == "Ingreso" and not refund and "income" in self.disabledSummaryKinds: continue
            if kind != "Gasto":
                if refund and "expenses" not in self.disabledSummaryKinds:
                    result.append(movement)
                elif not refund:
                    result.append(movement)
                continue
            if "expenses" in self.disabledSummaryKinds: continue
            result.append(movement)
        return result

    def applyCategoryRowColors(self):
        filters = (
            (getattr(self, "tableFilter", None), "category"),
            (getattr(
                getattr(self, "duplicatesTable", None),
                "tableFilter", None), "category"),
            (getattr(self, "conceptsFilter", None), "category"),
            (getattr(self, "availableConceptsFilter", None), "name"),
        )
        for tableFilter, column in filters:
            if tableFilter is not None:
                tableFilter.setCategoryRowColors(
                    self.categoryColors, column)

    def configureTableVisualization(self):
        self.tableAlternateRows.set(True)
        setTableVisualization(
            owner=self.contentWindow,
            alternateRows=True,
            categoryText=self.tableCategoryText.get(),
            categoryCells=self.tableCategoryCells.get(),
            borders=self.tableBorders.get(),
            autoFitColumns=self.tableAutoFitColumns.get())

    def rememberSettingsMenuPosition(self):
        pointerX, pointerY = self.window.winfo_pointerx(), self.window.winfo_pointery()
        x = self.menu.winfo_rootx() + self.menu.xposition(2)
        y = pointerY + 10
        self.settingsMenuPosition = (x if x > 0 else max(0, pointerX - 20), max(0, y))
