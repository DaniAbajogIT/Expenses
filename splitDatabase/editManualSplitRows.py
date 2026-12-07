class EditSplitDetailsMixinEditmanualsplitrows:
    def showParentRows(self):
        if not hasattr(self, "table"): return
        if self.previewCandidates: return
        for item in self.table.get_children(): self.table.delete(item)
        self.childTitle.set(
            " | To add: 0 | Assigned: 0,00 €")
        self.tableFilter.load()

    def addManualSplits(self):
        parents = sorted(self.parentMovements(), key=lambda row: (row[1], row[0]),
                         reverse=self.dateDescending)
        selected = self.table.selection()
        parent = None
        if selected:
            item = selected[0]
            if self.previewCandidates and item.isdigit():
                parent = self.previewCandidates[int(item)][0]
            elif not self.previewCandidates and item.isdigit() and int(item) < len(parents):
                parent = parents[int(item)]
        selectedParents = [
            movement for movement in parents
            if str(movement[0]) in self.parentTable.selection()]
        if len(selectedParents) == 1: parent = selectedParents[0]
        if parent is None and len(parents) == 1: parent = parents[0]
        if parent is None:
            messagebox.showinfo(
                "Select movement", "Select the movement to split in the parent table first.",
                parent=self.window)
            return
        count = simpledialog.askinteger(
            "Manual splits", "Number of splits:", initialvalue=2, minvalue=2,
            maxvalue=20, parent=self.window)
        if count is None: return
        total = abs(parent[4])
        base, remainder = divmod(total, count)
        concepts = dict(self.connection.execute(
            "SELECT movementId, concept FROM movement_concepts"))
        concept = concepts.get(parent[0], parent[3])
        for offset in range(count):
            index = len(self.previewCandidates)
            cents = base + (1 if offset < remainder else 0)
            self.previewCandidates.append(
                (parent, parent[1], f"{concept} {offset + 1}", cents, parent[5]))
            self.included[index] = True
            self.factors[index] = Decimal("1")
            self.manualRows.add(index)
        self.recalculate()

    def removeSelectedDetail(self):
        selected = self.table.selection()
        if not selected:
            messagebox.showinfo(
                "Select detail", "Select one or more child movements to stop using.",
                parent=self.window)
            return
        remove = sorted({int(item) for item in selected if item.isdigit()},
                        reverse=True)
        if not remove:
            messagebox.showinfo(
                "Child movement required",
                "Select a child movement in the split preview first.",
                parent=self.window)
            return
        for index in remove:
            detail = self.previewCandidates[index]
            self.removedDetailKeys.add((
                detail[1], detail[2], detail[3], detail[4]))
            self.previewCandidates.pop(index)
            self.manualRows = {value - 1 if value > index else value
                               for value in self.manualRows if value != index}
            self.included = {key - 1 if key > index else key: value
                             for key, value in self.included.items() if key != index}
            self.factors = {key - 1 if key > index else key: value
                            for key, value in self.factors.items() if key != index}
        self.recalculate()
        self.table.selection_remove(self.table.selection())

    def editSplitValue(self, event):
        if self.table.identify_region(event.x, event.y) != "cell": return
        column = self.table.column(self.table.identify_column(event.x), "id")
        if column not in ("detailDate", "detail", "amount"): return
        item = self.table.identify_row(event.y)
        if not item or not item.isdigit() or int(item) not in self.manualRows: return
        index = int(item)
        old = self.previewCandidates[index]
        if column == "detail":
            value = simpledialog.askstring(
                "Split concept", "Concept:", initialvalue=old[2], parent=self.window)
            if value is None or not value.strip(): return "break"
            self.previewCandidates[index] = (old[0], old[1], value.strip(), *old[3:])
        else:
            title = "Split date" if column == "detailDate" else "Split amount"
            prompt = "Date:" if column == "detailDate" else "Amount:"
            value = simpledialog.askstring(
                title, prompt, initialvalue=self.table.set(item, column),
                parent=self.window)
            if value is None: return "break"
            try:
                parsed = (parseBankDate(value) if column == "detailDate"
                          else abs(parseBankAmount(value)))
            except ValueError as error:
                messagebox.showerror(title, str(error), parent=self.window)
                return "break"
            previousAssignments = self.assignmentAmounts()
            replacement = (old[0], parsed, *old[2:]) if column == "detailDate" else (
                old[0], old[1], old[2], parsed, old[4])
            self.previewCandidates[index] = replacement
            if column == "amount" and not self.rebalanceSplitSiblings(
                    index, previousAssignments):
                self.previewCandidates[index] = old
                return "break"
        self.recalculate()
        return "break"
