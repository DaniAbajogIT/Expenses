class EditSplitDetailsMixinEditsplitfactors:
    def readFactor(self, value):
        try:
            factor = Decimal(str(value).replace(",", "."))
            if not factor.is_finite() or factor < 0:
                raise ValueError
            return factor
        except (InvalidOperation, ValueError):
            messagebox.showerror("Invalid factor",
                                 "Enter a factor of zero or greater.", parent=self.window)
            return Decimal("0.5")

    def applyDefaultFactor(self, event=None):
        factor = self.readFactor(self.defaultFactor.get())
        self.factors = {index: factor for index in self.factors}
        self.defaultFactor.set(str(factor).replace(".", ","))
        self.recalculate()

    def clickSplitCell(self, event):
        if self.table.identify_region(event.x, event.y) != "cell": return
        if self.table.column(self.table.identify_column(event.x), "id") != "include": return
        item = self.table.identify_row(event.y)
        if not item or not item.isdigit(): return "break"
        index = int(item)
        self.included[index] = not self.included[index]
        self.recalculate()
        items = self.table.get_children()
        position = items.index(item) if item in items else -1
        if 0 <= position < len(items) - 1:
            self.table.selection_set(items[position + 1])
            self.table.see(items[position + 1])
            self.table.focus(items[position + 1])
        return "break"

    def editSplitFactor(self, event):
        if self.table.identify_region(event.x, event.y) != "cell": return
        if self.table.column(self.table.identify_column(event.x), "id") != "factor": return
        item = self.table.identify_row(event.y)
        if not item or not item.isdigit(): return "break"
        return self.openSplitFactor(item)

    def openSplitFactor(self, item):
        bounds = self.table.bbox(item, "factor")
        if not bounds: return "break"
        self.factorEditItem = item
        self.factorEditor.delete(0, "end")
        self.factorEditor.insert(0, self.table.set(item, "factor"))
        x, y, width, height = bounds
        self.factorEditor.place(x=x, y=y, width=width, height=height)
        self.factorEditor.focus_set()
        self.factorEditor.selection_range(0, "end")
        return "break"

    def moveSplitFactor(self, event=None):
        item = self.factorEditItem
        if item is None: return "break"
        rows = self.table.get_children()
        self.saveSplitFactor()
        if self.factorEditItem is not None: return "break"
        target = nextEditableCell(self.table, item, "factor", ("factor",), rows, item)
        while target and not target[0].isdigit():
            target = nextEditableCell(
                self.table, target[0], "factor", ("factor",),
                self.table.get_children(), target[0])
        if target and revealTableCell(self.table, *target): self.openSplitFactor(target[0])
        return "break"

    def saveSplitFactor(self, event=None):
        if self.factorEditItem is None: return True
        factor = self.readFactor(self.factorEditor.get())
        index = int(self.factorEditItem)
        previousAssignments = self.assignmentAmounts()
        oldFactor = self.factors[index]
        self.factors[index] = factor
        if not self.rebalanceSplitSiblings(index, previousAssignments):
            self.factors[index] = oldFactor
            return "break"
        self.factorEditor.place_forget()
        self.factorEditItem = None
        self.recalculate()
        return "break"

    def assignmentAmounts(self):
        return {
            index: amount for _, _, _, _, _, _, _, _, _, index, amount
            in self.assignments}

    def rebalanceSplitSiblings(self, index, previousAssignments):
        parent = self.previewCandidates[index][0]
        if parent is None or index not in previousAssignments:
            return True
        parentTotal = abs(parent[4])
        desired = weightedCents(
            self.previewCandidates[index][3], self.factors[index])
        if desired > parentTotal:
            sourceAmount = abs(self.previewCandidates[index][3])
            self.factors[index] = (
                Decimal(parentTotal) / Decimal(sourceAmount)
                if sourceAmount else Decimal(0))
            desired = parentTotal
        siblings = [
            siblingIndex for siblingIndex, amount
            in previousAssignments.items()
            if siblingIndex != index
            and self.previewCandidates[siblingIndex][0] is not None
            and self.previewCandidates[siblingIndex][0][0] == parent[0]]
        currentTotal = previousAssignments[index] + sum(
            previousAssignments[siblingIndex]
            for siblingIndex in siblings)
        excess = max(
            0, currentTotal - previousAssignments[index]
            + desired - parentTotal)
        if excess <= 0: return True
        siblingTotal = sum(
            previousAssignments[siblingIndex]
            for siblingIndex in siblings)
        if siblingTotal < excess:
            messagebox.showerror(
                "Split amount",
                "There is not enough amount in the other child movements "
                "to accommodate this increase.",
                parent=self.window)
            return False
        remainingReduction = excess
        for position, siblingIndex in enumerate(siblings):
            oldAmount = previousAssignments[siblingIndex]
            reduction = (
                remainingReduction if position == len(siblings) - 1
                else min(
                    oldAmount,
                    (excess * oldAmount + siblingTotal // 2)
                    // siblingTotal))
            newAmount = max(0, oldAmount - reduction)
            sourceAmount = abs(
                self.previewCandidates[siblingIndex][3])
            self.factors[siblingIndex] = (
                Decimal(newAmount) / Decimal(sourceAmount)
                if sourceAmount else Decimal(0))
            remainingReduction -= oldAmount - newAmount
        return remainingReduction == 0

    def cancelSplitFactor(self, event=None):
        self.factorEditor.place_forget()
        self.factorEditItem = None
        return "break"
