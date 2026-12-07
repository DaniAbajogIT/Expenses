class NavigateConceptRowsMixin:
    def selectConcept(self, event=None):
        selection = self.conceptsTable.selection()
        description = self.conceptsTable.set(selection[0], "description") if selection else None
        if description == self.conceptSelected: return
        if not self.saveCategory():
            if self.conceptSelected in self.conceptItems:
                self.conceptsTable.selection_set(self.conceptItems[self.conceptSelected])
            return
        self.conceptSelected = description
        self.conceptInitialValue = self.groupCategory(description)
        self.categoryValue.set(self.conceptInitialValue)

    def moveConcept(self, offset):
        items = self.conceptsTable.get_children()
        if not items: return "break"
        selected = self.conceptsTable.selection()
        position = items.index(selected[0]) if selected else -1
        target = min(len(items) - 1, max(0, position + offset))
        if selected:
            self.conceptsTable.selection_remove(*selected)
        self.conceptsTable.selection_set(items[target])
        self.conceptsTable.focus(items[target])
        self.conceptsTable.see(items[target])
        return "break"

    def moveEditedConcept(self, offset):
        if not self.finishCategoryEdit(): return "break"
        if not self.finishConceptTextEdit(): return "break"
        self.conceptsTable.focus_set()
        return self.moveConcept(offset)

    def showConceptMovements(self, event):
        return self.showConceptMovementsAt(event.x, event.y)

    def scheduleConceptMovements(self, event):
        if self.conceptTooltipAfter is not None:
            try: self.conceptsTable.after_cancel(self.conceptTooltipAfter)
            except tk.TclError: pass
        x, y = event.x, event.y
        self.conceptTooltipAfter = self.conceptsTable.after(
            700, lambda: self.showConceptMovementsAt(x, y))

    def showConceptMovementsAt(self, x, y):
        self.conceptTooltipAfter = None
        if not self.window.winfo_exists(): return
        try:
            region = self.conceptsTable.identify_region(x, y)
            column = self.conceptsTable.identify_column(x)
            columnId = self.conceptsTable.column(column, "id")
        except tk.TclError:
            return self.hideConceptMovements()
        if region != "cell" or columnId not in ("description", "category"):
            return self.hideConceptMovements()
        item = self.conceptsTable.identify_row(y)
        if not item: return self.hideConceptMovements()
        description = self.conceptsTable.set(item, "description")
        members = self.conceptMembers.get(description, set())
        rows = [
            movement for member in members
            for movement in self.movementsByDescription.get(member, ())]
        rows.sort(key=lambda row: (row[1], row[0]), reverse=True)
        lines = [
            f"{row[1]}  |  {formatAmount(row[4])}  |  "
            f"{self.movementConcepts.get(row[0], row[3])}"
            for row in rows[:12]]
        if len(rows) > len(lines):
            lines.append(f"... {len(rows) - len(lines)} more")
        if not lines: lines = ["No movements"]
        if self.conceptTooltip is None:
            self.conceptTooltip = ttk.Label(
                self.conceptsTable, padding=6, relief="solid",
                justify="left")
        self.conceptTooltip.configure(text="\n".join(lines))
        self.conceptTooltip.update_idletasks()
        width = min(
            self.conceptTooltip.winfo_reqwidth(),
            max(200, self.conceptsTable.winfo_width() - 20))
        height = self.conceptTooltip.winfo_reqheight()
        left = min(
            x + 8,
            max(4, self.conceptsTable.winfo_width() - width - 4))
        top = max(4, y - height - 8)
        self.conceptTooltip.place(
            x=left, y=top, width=width, height=height)

    def hideConceptMovements(self, event=None):
        if self.conceptTooltipAfter is not None:
            try: self.conceptsTable.after_cancel(self.conceptTooltipAfter)
            except tk.TclError: pass
            self.conceptTooltipAfter = None
        if self.conceptTooltip is not None:
            try:
                if self.conceptTooltip.winfo_exists():
                    self.conceptTooltip.place_forget()
            except tk.TclError:
                self.conceptTooltip = None
