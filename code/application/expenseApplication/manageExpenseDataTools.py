class ManageExpenseToolsMixinManageexpensedatatools:
    def openMovementDecomposition(
            self, movementId=None, initialCategories=None,
            initialMonth=None, createNewDatabase=True,
            initialCategory=None, initialMovements=None,
            splitInCategories=False, splitInOtherSql=False):
        return openMovementDecompositionAction(
            self, MovementDecompositionView, movementId, initialCategories,
            initialMonth, createNewDatabase, initialCategory,
            initialMovements, splitInCategories, splitInOtherSql)

    def openChartDecomposition(
            self, month, label, categories, mode="database"):
        return openChartDecompositionAction(
            self, month, label, categories, mode)

    def openMonthlyChartSplit(self, month, kind, mode):
        movementType = {
            "income": "Ingreso",
            "expenses": "Gasto",
            "profit": None,
        }[kind]
        movements = [
            movement[0] for movement in self.reportedMovements
            if movement[1].startswith(month)
            and (movementType is None
                 or movement[2] == movementType)]
        categories = {
            self.movementCategory(identifier, original)
            for identifier, _, _, original, _, _
            in self.reportedMovements
            if identifier in movements}
        return self.openMovementDecomposition(
            initialMovements=movements,
            initialCategory=(
                next(iter(categories)) if len(categories) == 1 else None),
            splitInCategories=mode == "categories",
            splitInOtherSql=mode == "database")

    def openSplitDatabase(self, path):
        return openSplitDatabaseAction(self, path)

    def openDatabaseMerge(self, initialSource=None):
        return openDatabaseMergeAction(
            self, DatabaseMergeView, initialSource)

    def openBankConnection(self):
        if not self.finishCategoryEdit() or not self.finishMovementCategoryEdit():
            return
        try:
            from showBankConnection import BankConnectionView
        except ModuleNotFoundError as error:
            if error.name not in ("jwt", "cryptography"):
                raise
            messagebox.showerror(
                "Bank connection unavailable",
                "Enable Banking needs PyJWT. Install it with:\n\n"
                r"py -m pip install ""PyJWT[crypto]>=2.8,<3""",
                parent=self.window)
            return
        BankConnectionView(
            self.window, self.openDownloadedBankMovements)

    def openDownloadedBankMovements(self, movements):
        if movements is None:
            return openDatabaseMergeAction(
                self, DatabaseMergeView, "file")
        data = {
            "movements": movements,
            "categories": [],
            "assignments": {},
            "concepts": {},
        }
        openDatabaseMergeAction(
            self, DatabaseMergeView, "bank", data)

    def exportMovementRows(self):
        return exportMovementRowsAction(self, exportMovements)

    def refreshDatabaseApplications(self):
        for application in list(self.databaseApplications.values()):
            application.refresh()

    def openTransferPairs(self):
        return openTransferPairsAction(self, TransferPairsView)

    def openBankComparison(self):
        workspace = self.tabWorkspace
        choices = (workspace.orderedDatabaseChoices()
                   if workspace is not None else [("Active database", self.connection)])
        BankComparisonView(
            self.window, lambda: self.connection, self.refresh,
            self.activeDateDescending, databaseChoices=choices)

    def openImport(self):
        application = self.activeApplication()
        SheetView(
            application.window, lambda: application.connection,
            application.refreshAfterImport,
            application.activeDateDescending)

    def openGeneric(self):
        application = self.activeApplication()
        GenericView(
            application.window, lambda: application.connection,
            application.refreshAfterImport,
            dateDescending=application.activeDateDescending)

    def refreshAfterImport(self):
        self.refresh()
        accepted = getAcceptedDuplicates(self.connection)
        groups = findDuplicateGroups(self.allMovements)
        if any(movement[0] not in accepted for group in groups
               for movement in sorted(group, key=lambda row: row[0])[1:]):
            self.openDuplicates(allDates=True)

    def activeApplication(self):
        workspace = self.tabWorkspace
        if workspace is None: return self
        return workspace.databaseApplications.get(
            workspace.databaseTabs.select(), self)
