class ManageExpensePeriodRangeMixin:
    def loadConcepts(self, movements):
        selected = self.conceptSelected if self.conceptConnection is self.connection else None
        effective = [self.movementConcepts.get(movement[0], movement[3]) for movement in movements]
        descriptions = sorted(set(effective), key=lambda value: (value.casefold(), value))
        rules = self.connection.execute("SELECT id, pattern, replacement FROM concept_reduction_rules ORDER BY id").fetchall()
        grouped = groupConcepts(
            descriptions, rules, self.activeReducedConcepts)
        reducedGrouped = groupConcepts(
            descriptions, rules, True)
        self.reducedConceptMembers = reducedGrouped
        mappings = self.connection.execute(
            "SELECT description, category FROM concept_categories "
            "WHERE category != '' ORDER BY lower(description)").fetchall()
        self.originalConceptCount = len(
            set(effective) | {description for description, _ in mappings})
        self.usedConceptCount = len(set(effective))
        reducedMembers = set().union(
            *reducedGrouped.values(), set())
        self.reducedConceptCount = (
            len(reducedGrouped)
            + sum(
                description not in reducedMembers
                for description, _ in mappings))
        self.conceptMembers, self.conceptMovementIds, movementTypes = (
            prepareConceptGroups(
                movements, self.movementConcepts, grouped))
        shownMembers = set().union(
            *self.conceptMembers.values(), set())
        movementKeys = {}
        for movement in movements:
            concept = self.movementConcepts.get(
                movement[0], movement[3])
            for key in {
                    normalizeConcept(concept),
                    normalizeConcept(conceptWithoutReference(concept))}:
                movementKeys.setdefault(key, set()).add(movement[0])
        for description, category in mappings:
            if description in shownMembers: continue
            identifiers = movementKeys.get(
                normalizeConcept(description), set())
            reduced = normalizeConcept(
                conceptWithoutReference(description))
            identifiers = identifiers | movementKeys.get(reduced, set())
            self.conceptMembers[description] = {description}
            self.conceptMovementIds[description] = identifiers
            shownMembers.add(description)
        self.conceptsFilter.clear(False)
        self.conceptItems = {}
        for index, description in enumerate(sorted(self.conceptMembers, key=self.conceptOrder)):
            item = str(index)
            self.conceptItems[description] = item
            members = self.conceptMembers[description]
            types = [
                movementType for member in members
                for movementType in movementTypes.get(member, ())]
            tags = ("incomeConcept",) if types and all(
                movementType.casefold() in ("income", "ingreso")
                for movementType in types) else ()
            self.conceptsTable.insert(
                "", "end", iid=item,
                values=(
                    description, self.groupCategory(description),
                    "Yes" if self.conceptMovementIds.get(
                        description) else "No"),
                tags=tags)
        self.conceptsFilter.load()
        self.conceptConnection = self.connection
        self.conceptSelected = selected if selected in self.conceptItems else None
        self.conceptInitialValue = self.groupCategory(self.conceptSelected)
        self.categoryValue.set(self.conceptInitialValue)
        if self.conceptSelected is not None:
            self.conceptsTable.selection_set(self.conceptItems[self.conceptSelected])

    def applyPeriod(self, event=None):
        try:
            start = self.periodStart.get().strip()
            end = self.periodEnd.get().strip()
            if start: start = validateDate(start)
            if end: end = validateDate(end)
            if start and end and start > end: raise ValueError("The start date must not be after the end date.")
        except ValueError as error:
            self.restorePeriodInputs()
            messagebox.showerror("Invalid period", str(error), parent=self.window)
            return False
        self.periodStart.set(start)
        self.periodEnd.set(end)
        monthCount = self.countPeriodMonths(start, end)
        periodMonths = str(monthCount) if monthCount else ""
        allRange = self.allMovementDateRange()
        period = ("", "") if (start, end) == allRange else (start, end)
        if self.period == period:
            if not self.restoringView and not             self.viewSettings.save(
                "period", [*period, periodMonths]):
                self.restorePeriodInputs()
                return False
            if (start, end) != self.appliedPeriodInputs:
                self.periodMonths.set(periodMonths)
                self.appliedPeriodMonths = periodMonths
            self.appliedPeriodInputs = (start, end)
            return True
        if not finishRefreshEditors(self):
            self.restorePeriodInputs()
            return False
        try:
            with self.connection:
                if start and period != ("", "") and not self.restoringView:
                    self.connection.execute(
                        "UPDATE movements SET date = ? WHERE type = 'Ajuste de saldo'", (start,))
                if not self.restoringView:
                    beforeViewSetting = self.connection.total_changes
                    self.connection.execute(
                        "INSERT INTO app_settings (key, value) VALUES ('view_period', ?) "
                        "ON CONFLICT(key) DO UPDATE SET value = excluded.value "
                        "WHERE app_settings.value != excluded.value",
                        (json.dumps([*period, periodMonths]),))
        except sqlite3.Error as error:
            self.restorePeriodInputs()
            messagebox.showerror("Settings",
                                 f"Cannot apply period: {error}", parent=self.window)
            return False
        if not self.restoringView:
            self.editViewChangeCount += self.connection.total_changes - beforeViewSetting
        self.period = period
        self.appliedPeriodInputs = (start, end)
        self.periodMonths.set(periodMonths)
        self.appliedPeriodMonths = periodMonths
        if not self.restoringView: self.refresh()
        return True

    def restorePeriodInputs(self):
        self.periodStart.set(self.appliedPeriodInputs[0])
        self.periodEnd.set(self.appliedPeriodInputs[1])
        self.periodMonths.set(self.appliedPeriodMonths)

    def countPeriodMonths(self, start, end):
        if not start or not end: return 0
        first = date.fromisoformat(start)
        last = date.fromisoformat(end)
        return (
            (last.year - first.year) * 12
            + last.month - first.month + 1)

    def allMovementDateRange(self):
        if getattr(
                self, "movementDateRangeSource", None
        ) is self.allMovements:
            return self.movementDateRange
        dates = []
        for movement in self.allMovements:
            try: dates.append(date.fromisoformat(validateDate(movement[1])))
            except ValueError: continue
        result = (
            (min(dates).isoformat(), max(dates).isoformat())
            if dates else ("", ""))
        self.movementDateRangeSource = self.allMovements
        self.movementDateRange = result
        return result

    def applyRecentMonths(self, event=None):
        text = self.periodMonths.get().strip()
        if not text: return
        try:
            if not text.isascii() or not text.isdigit() or int(text) < 1:
                raise ValueError("Enter a positive whole number of months.")
            months = int(text)
            today = date.today()
            if months > (today.year - 1) * 12 + today.month - 1:
                raise ValueError("The number of months is too large.")
        except ValueError as error:
            self.periodMonths.set(self.appliedPeriodMonths)
            messagebox.showerror("Invalid period", str(error), parent=self.window)
            return
        self.setRecentPeriod(months)

    def setRecentPeriod(self, months):
        if months:
            today = date.today()
            monthIndex = today.year * 12 + today.month - months
            year, month = divmod(monthIndex, 12)
            start = date(year, month + 1, 1)
            end = date(today.year, today.month, monthrange(today.year, today.month)[1])
            self.periodStart.set(start.isoformat())
            self.periodEnd.set(end.isoformat())
        else:
            start, end = self.allMovementDateRange()
            if start and end:
                startDate = date.fromisoformat(start)
                endDate = date.fromisoformat(end)
                months = (
                    (endDate.year - startDate.year) * 12
                    + endDate.month - startDate.month + 1)
                self.periodStart.set(start)
                self.periodEnd.set(end)
            else:
                self.periodStart.set("")
                self.periodEnd.set("")
        if self.applyPeriod():
            self.appliedPeriodMonths = str(months) if months else ""
            self.periodMonths.set(self.appliedPeriodMonths)
            if not self.restoringView:
                self.viewSettings.save("period", [*self.period, self.appliedPeriodMonths])
