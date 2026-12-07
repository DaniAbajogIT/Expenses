class ManageExpenseToolsMixinManageexpenseconcepttools:
    def updateConceptCount(self):
        total = getattr(
            self, "originalConceptCount", len(self.conceptMembers))
        reduced = getattr(
            self, "reducedConceptCount", len(self.conceptMembers))
        used = getattr(
            self, "usedConceptCount",
            sum(bool(self.conceptMovementIds.get(description))
                for description in self.conceptMembers))
        unassigned = sum(
            len({
                self.categoryForConcept(member)
                for member in members}) != 1
            or all(
                not self.categoryForConcept(member)
                for member in members)
            for members in self.reducedConceptMembers.values())
        self.conceptsCount.set(formatCountSummary((
            ("Concepts", total),
            ("Reduced", reduced),
            ("Used", used),
            ("Uncategorized", unassigned)), prefix=" |  "))
        self.uncategorizedCount.set("")

    def groupCategory(self, description):
        if description is None: return ""
        values = {self.categoryForConcept(member)
                  for member in self.conceptMembers[description]}
        return next(iter(values)) if len(values) == 1 else "<Multiple>"

    def categoryForConcept(self, description):
        direct = self.categories.get(description, "")
        if direct: return direct
        return self.categories.get(
            conceptWithoutReference(description), "")

    def conceptOrder(self, description):
        complete = bool(self.groupCategory(description)) and not (
            self.groupCategory(description) == "<Multiple>")
        complete = complete or all(
            self.categoryForConcept(member)
            for member in self.conceptMembers[description])
        used = bool(self.conceptMovementIds.get(description))
        return (
            complete, not used, description.casefold(), description)

    def changeConceptMode(self):
        if not self.finishCategoryEdit() or not self.saveCategory():
            self.reducedConcepts.set(self.activeReducedConcepts)
            return
        if not self.viewSettings.save("reducedConcepts", self.reducedConcepts.get()):
            self.reducedConcepts.set(self.activeReducedConcepts)
            return
        self.activeReducedConcepts = self.reducedConcepts.get()
        self.refresh()

    def openConceptRules(self):
        if not self.finishCategoryEdit() or not self.saveCategory(): return
        ConceptRulesView(self.window, lambda: self.connection, self.refresh)

    def openCategoryComparison(self):
        return openCategoryComparisonAction(
            self, CategoryComparisonView)

    def openCategoryMappings(self):
        return openCategoryMappingsAction(
            self, CategoryMappingsView)

    def openDuplicates(self, allDates=False):
        application = self.activeApplication()
        if not finishToolEditors(application): return
        application.duplicatesAllDates = allDates
        application.refresh()
        if application.duplicatesWindow.state() == "withdrawn":
            configureToolWindow(application.duplicatesWindow, "Find duplicates")
        else:
            application.duplicatesWindow.lift()
            application.duplicatesWindow.focus_set()
        application.duplicatesWindow.title("Find duplicates (all dates)" if allDates else "Find duplicates")

    def closeDuplicates(self):
        if not self.finishMovementAmountEdit(): return
        if not self.finishMovementCategoryEdit(): return
        if not self.finishMovementConceptEdit(): return
        self.duplicatesWindow.withdraw()

    def openProductSanity(self):
        from projectTickets.showProductSanity import (
            ProductSanityView)
        application = self.activeApplication()
        ProductSanityView(
            application.window, application.connection)
