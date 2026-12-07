class CalculateSplitPreviewMixin:
    def availableParentMovements(self):
        created = {row[0] for row in self.connection.execute(
            "SELECT createdMovementId FROM decomposition_created_movements")}
        movements = [movement for movement in getMovements(self.connection)
                     if movement[0] not in created
                     and movement[2].casefold() in ("gasto", "expense")]
        seeds = self.connection.execute(
            "SELECT movementId, date, type, description, cents, account "
            "FROM decomposition_original_movements").fetchall()
        return movements + [seed for seed in seeds
                            if seed[2].casefold() in ("gasto", "expense")
                            and all(seed[0] != movement[0]
                                    for movement in movements)]

    def preview(self, detailRows):
        self.detailRows = sorted(detailRows, key=lambda row: (row[1], row[0]))
        self.detailRows = [
            detail for detail in self.detailRows
            if (detail[1], detail[3], detail[4], detail[5])
            not in self.removedDetailKeys]
        self.manualRows.clear()
        parents = sorted(self.parentMovements(), key=lambda row: (row[1], row[0]))
        self.previewCandidates = matchSplitMovements(
            parents, self.detailRows, parents)
        self.previewCandidates = [
            (None, *candidate[1:]) if (
                candidate[0] and candidate[0][0] in self.unlinkedParentIds)
            else candidate for candidate in self.previewCandidates]
        self.included = {index: True for index in range(len(self.previewCandidates))}
        factor = self.readFactor(self.defaultFactor.get())
        self.factors = {index: factor for index in range(len(self.previewCandidates))}
        self.recalculate()

    def recalculate(self):
        parentCategories, parentConcepts, parentCategoryNames = (
            self.loadSplitCategoryState())
        previewRows = self.calculateSplitPreview()
        self.renderSplitRows(
            previewRows, parentCategories, parentConcepts,
            parentCategoryNames)
        self.renderSplitParents()
        self.updateSplitSummary(previewRows)

    def loadSplitCategoryState(self):
        self.splitCategoryRules = [
            (normalizeConcept(pattern), category)
            for pattern, category in self.connection.execute(
                "SELECT pattern, category FROM concept_reduction_rules "
                "WHERE category != '' ORDER BY id")]
        parentCategories = dict(self.connection.execute(
            "SELECT description, category FROM concept_categories"))
        parentConcepts = dict(self.connection.execute(
            "SELECT movementId, concept FROM movement_concepts"))
        parentCategoryNames = {
            row[0] for row in self.connection.execute("SELECT name FROM concepts")}
        self.splitParentCategories = parentCategories
        self.newCategories = set()
        self.assignments = []
        self.covered = {}

        return parentCategories, parentConcepts, parentCategoryNames

    def calculateSplitPreview(self):
        covered = self.covered
        assignedLast = {}
        usedChildKeys = self.usedChildKeys()
        previewRows = []
        for index, (parent, detailDate, detail, cents, account) in enumerate(
                self.previewCandidates):
            factor = self.factors[index]
            weighted = weightedCents(cents, factor)
            parent = self.selectSplitParent(
                index, parent, detailDate, detail, cents, account,
                weighted, covered)
            unlinked = (detailDate, detail, cents, account) in self.unlinkedDetailKeys
            if (detailDate, detail, cents, account) in usedChildKeys:
                result = "Already split"
            elif (parent is not None and self.useMonthChild.get()
                  and not childWithinDays(parent[1], detailDate)):
                result = "Unassigned: outside parent 30 days"
            elif unlinked:
                result = "Unlinked split"
            elif parent is None:
                result = "Unassigned: before first parent"
            elif not self.included[index]:
                result = "Excluded"
            else:
                target = abs(parent[4])
                covered[parent[0]] = covered.get(parent[0], 0)
                if covered[parent[0]] >= target:
                    result = "Unassigned: parent amount filled"
                else:
                    remaining = target - covered[parent[0]]
                    assigned = min(weighted, remaining)
                    assignedFactor = (
                        Decimal(assigned) / Decimal(abs(cents))
                        if assigned != weighted and cents else factor)
                    result = f"Assigned to #{parent[0]}"
                    if assigned < weighted:
                        result += (
                            f" (partial: {formatAmount(assigned)} of "
                            f"{formatAmount(weighted)}; "
                            f"{formatAmount(weighted - assigned)} unassigned)")
                    covered[parent[0]] += assigned
                    weighted = assigned
                    factor = assignedFactor
                    self.assignments.append((
                        parent[0], parent[1], parent[3], detailDate,
                        detail, cents, account, target, factor, index,
                        weighted))
                    assignedLast[parent[0]] = index
            previewRows.append((index, parent, detailDate, detail, cents,
                                factor, weighted, result))
        for parentId, index in assignedLast.items():
            parent = self.previewCandidates[index][0]
            if covered.get(parentId, 0) < abs(parent[4]):
                remaining = abs(parent[4]) - covered.get(parentId, 0)
                previewRows[index] = (
                    *previewRows[index][:-1],
                    previewRows[index][-1] +
                    f" (remaining {formatAmount(remaining)} will use "
                    f"{parent[3]} (split remainder))")
            if covered.get(parentId, 0) > abs(parent[4]):
                previewRows[index] = (
                    *previewRows[index][:-1],
                    previewRows[index][-1] +
                    f" (over by {formatAmount(covered[parentId] - abs(parent[4]))})")
        previewRows.sort(
            key=lambda row: ((row[1][1], row[1][0]) if row[1]
                             else (row[2], row[0])),
            reverse=self.dateDescending)

        return previewRows

    def selectSplitParent(
            self, index, parent, detailDate, detail, cents, account,
            weighted, covered):
        if index in self.manualRows or parent is None: return parent
        candidates = [
            available for available in self.parentMovements()
            if available[1] <= detailDate]
        candidates.sort(
            key=lambda row: (row[1], row[0]), reverse=True)
        matching = next(
            (available for available in candidates
             if covered.get(available[0], 0) + weighted
             <= abs(available[4])), None)
        withRemaining = next(
            (available for available in candidates
             if covered.get(available[0], 0) < abs(available[4])), None)
        selected = matching or withRemaining or (
            candidates[0] if candidates else parent)
        self.previewCandidates[index] = (
            selected, detailDate, detail, cents, account)
        return selected
