class RenderSplitMixin:
    def renderSplitRows(self, previewRows, parentCategories, parentConcepts, parentCategoryNames):
        for item in self.table.get_children(): self.table.delete(item)
        for index, parent, detailDate, detail, cents, factor, weighted, result in previewRows:
            assigned = result.startswith("Assigned")
            parentCategory = (
                parentCategories.get(
                    parentConcepts.get(parent[0], parent[3]), "")
                if parentConcepts.get(parent[0]) != parent[3]
                else parentCategories.get(parent[3], "")
            ) if parent is not None else ""
            childCategory = self.splitCategory(detail, parentCategory)
            sourceCategory = (
                self.childCategories.get(detail, "")
                or parentCategory)
            displayCategory = self.categoryMappings.get(
                sourceCategory, childCategory)
            childCategoryLabel = (
                f"{displayCategory} *"
                if displayCategory and displayCategory not in parentCategoryNames
                else displayCategory)
            if sourceCategory and sourceCategory not in parentCategoryNames:
                self.newCategories.add(sourceCategory)
            self.table.insert("", "end", iid=str(index), values=(
                "Add" if assigned else "Already" if result == "Already split" else "Skip",
                parent[1] if assigned else "",
                ((f"#{parent[0]} | {parent[3]}"
                  + (f" * {result}" if "partial:" in result else ""))
                 if assigned else result),
                parentCategory if assigned else "",
                formatAmount(abs(parent[4])) if assigned else "",
                formatAmount(weighted) if assigned else "",
                detailDate,
                detail,
                childCategoryLabel,
                formatAmount(cents),
                formatAmount(weighted),
                str(factor).replace(".", ",")),
                tags=("assigned",) if assigned else ("skipped",))
        self.tableFilter.load()
        if self.tableFilter.sortColumn is None:
            self.tableFilter.sort("include")

    def renderSplitParents(self):
        assignedByParent = {parentId: amount
                            for parentId, amount in self.covered.items()}
        for item in self.parentTable.get_children():
            existing = tuple(tag for tag in self.parentTable.item(item, "tags")
                             if tag not in ("assignedParent", "pendingParent"))
            parentId = int(item)
            tags = existing + (("assignedParent",)
                               if self.covered.get(parentId, 0) else ())
            if parentId in self.selectedParentIds and not self.covered.get(
                    parentId, 0):
                tags += ("pendingParent",)
            self.parentTable.item(item, tags=tags)
            self.parentTable.set(
                item, "assigned",
                formatAmount(assignedByParent[int(item)])
                if int(item) in assignedByParent else "")
        self.updateParentTitle()
        items = tuple(self.parentTable.get_children())
        groups = [[], [], []]
        for item in items:
            group = (0 if self.covered.get(int(item), 0)
                     else 1 if int(item) in self.selectedParentIds else 2)
            groups[group].append(item)
        order = [
            item for group in groups
            for item in sorted(
                group,
                key=lambda value: (
                    self.parentTable.set(value, "date"), int(value)),
                reverse=self.dateDescending)]
        for item in order:
            self.parentTable.move(item, "", "end")
        self.newCategoryButton.configure(
            text=f"New categories: {len(self.newCategories)}")

    def updateSplitSummary(self, previewRows):
        assigned = sum(
            assignedCents
            for _, _, _, _, _, _, _, _, _, _, assignedCents
            in self.assignments)
        total = sum(
            abs(cents) for _, _, _, cents, _ in self.previewCandidates)
        firstParentDate = min(
            (parent[1] for parent in self.parentMovements()),
            default=None)
        unassigned = [
            row for row in previewRows
            if firstParentDate is not None
            and row[2] >= firstParentDate
            and not row[7].startswith("Assigned")]
        unassignedAmount = sum(row[6] for row in unassigned)
        remainder = (
            "  |  Remainder: yes" if any(
                self.covered.get(parent[0], 0) < abs(parent[4])
                for parent in self.parentMovements()) and self.assignments else "")
        self.childTitle.set(
            f" | Total: {compactAmount(total)}"
            f" | To add: {compactAmount(assigned)}"
            f" | Unassigned: {len(unassigned)}"
            f" / {compactAmount(unassignedAmount)}{remainder}")

    def inspectChild(self, event):
        item = self.table.identify_row(event.y)
        if not item or not item.isdigit(): return
        index = int(item)
        if index >= len(self.previewCandidates): return
        _, childDate, childDescription, _, _ = self.previewCandidates[index]
        window = tk.Toplevel(self.window)
        configureToolWindow(
            window, f"Inspect child: {childDescription}", "900x420")
        window.transient(self.window)
        frame = ttk.Frame(window, padding=10)
        frame.pack(fill="both", expand=True)
        ttk.Label(
            frame,
            text=f"Child date: {childDate}    |    {childDescription}"
        ).pack(anchor="w", pady=(0, 8))
        table = ttk.Treeview(
            frame, columns=(
                "date", "description", "amount", "assigned", "remaining",
                "state"), show="headings")
        for column, title, width in (
                ("date", "Date", 100), ("description", "Description", 300),
                ("amount", "Amount", 110), ("assigned", "Assigned", 110),
                ("remaining", "Remaining", 110), ("state", "State", 110)):
            table.heading(column, text=title)
            table.column(column, width=width)
        table.pack(fill="both", expand=True)
        target = date.fromisoformat(childDate)
        parents = sorted(
            self.parentMovements(),
            key=lambda row: (
                abs((date.fromisoformat(row[1]) - target).days), row[1], row[0]))
        for parent in parents[:20]:
            assigned = self.covered.get(parent[0], 0)
            remaining = max(0, abs(parent[4]) - assigned)
            table.insert(
                "", "end", values=(
                    parent[1], parent[3], formatAmount(abs(parent[4])),
                    formatAmount(assigned), formatAmount(remaining),
                    "Available" if remaining else "Empty"))
        tableFilter = TableFilter(frame, table)
        tableFilter.controls.pack_forget()
        tableFilter.load()
        ttk.Button(
            frame, text="Close", command=window.destroy).pack(
                anchor="e", pady=(8, 0))
