


class ManageMovementEditingMixinActions1Mixin:
    def selectMovementCategoryCell(self, event):
        table = event.widget
        column = table.identify_column(event.x) if table.identify_region(event.x, event.y) == "cell" else ""
        item = table.identify_row(event.y)
        self.movementCategoryCell = (table, item) if column and table.column(column, "id") == "category" and item else None

    def toggleDuplicateAccepted(self, event):
        table = event.widget
        if table is not self.duplicatesTable: return
        if table.identify_region(event.x, event.y) != "cell": return
        if table.column(
                table.identify_column(event.x), "id") != "accepted":
            return
        item = table.identify_row(event.y)
        if not item: return "break"
        identifier, _ = self.movementItem(item)
        try:
            if table.set(item, "accepted") == "Yes":
                rejectDuplicates(self.connection, [identifier])
            else:
                acceptDuplicates(self.connection, [identifier])
            self.refresh()
        except sqlite3.Error as error:
            messagebox.showerror(
                "Database error", str(error), parent=self.window)
        return "break"

    def editMovementCategory(self, event):
        self.selectMovementCategoryCell(event)
        if self.movementCategoryCell is None: return
        if self.openMovementCategory(*self.movementCategoryCell):
            session = self.movementCategoryEdit
            session[0].after_idle(lambda: self.postMovementCategory(session))
        return "break"

    def editMovementConcept(self, event):
        table = event.widget
        if table.identify_region(event.x, event.y) != "cell": return
        if table.column(table.identify_column(event.x), "id") != "description": return
        item = table.identify_row(event.y)
        if not item: return "break"
        self.openMovementConcept(table, item)
        return "break"

    def openMovementConcept(self, table, item):
        if not self.finishMovementAmountEdit(): return "break"
        if not self.finishCategoryEdit() or not self.finishMovementCategoryEdit() or not self.finishMovementConceptEdit(refresh=False): return "break"
        if not table.exists(item): return "break"
        if table.selection():
            table.selection_remove(*table.selection())
        table.selection_set(item)
        table.focus(item)
        identifier, _ = self.movementItem(item)
        original = self.movementOriginals[identifier]
        editor = self.movementConceptEditors[table]
        displayed = table.set(item, "description")
        chartLabel = getattr(self, "monthMovementChartLabel", "")
        chartSuffix = f" ({chartLabel})" if chartLabel else ""
        if table is self.table and self.movementScopeActive and chartSuffix and displayed.endswith(chartSuffix):
            displayed = displayed[:-len(chartSuffix)]
        current = cleanConceptMetadata(displayed)
        if identifier in self.movementConcepts:
            self.movementConcepts[identifier] = current
        else:
            self.movementConcepts.pop(identifier, None)
        editor.delete(0, "end")
        editor.insert(0, current)
        bounds = table.bbox(item, "description")
        if not bounds: return "break"
        self.movementConceptEdit = (
            editor, identifier, original, self.connection)
        x, y, width, height = bounds
        editor.place(x=x, y=y, width=width, height=height)
        editor.focus_set()
        editor.selection_range(0, "end")
        return "break"

    def displayMovementConcept(
            self, identifier, original, splitParent=None):
        concept = self.movementConcepts.get(identifier, original)
        concept = cleanConceptMetadata(concept)
        if self.activeReducedConcepts:
            concept = conceptWithoutReference(concept)
        metadata = []
        if splitParent is not None:
            splitOriginal = self.splitOriginalConcepts.get(
                splitParent, original)
            metadata.append(f"Split: {splitOriginal}")
        elif normalizeConcept(concept) != normalizeConcept(original):
            metadata.append(f"Original: {original}")
        incomeId = getattr(
            self, "incomeCorrectionTargets", {}).get(identifier)
        if incomeId is not None:
            metadata.append(f"Corrected with income #{incomeId}")
        corrections = getattr(
            self, "incomeCorrectionSources", {}).get(identifier, ())
        if corrections:
            sources = ", ".join(
                f"expense #{expenseId} {formatAmount(amount)}"
                for expenseId, amount in corrections)
            metadata.append(f"Corrected by {sources}")
        return (f"{concept} ({'; '.join(metadata)})"
                if metadata else concept)

    def editMovementAmount(self, event):
        table = event.widget
        if table.identify_region(event.x, event.y) != "cell": return
        if table.column(table.identify_column(event.x), "id") != "amount": return
        item = table.identify_row(event.y)
        if not item: return "break"
        self.openMovementAmount(table, item)
        return "break"

    def openMovementAmount(self, table, item):
        if not self.finishMovementCategoryEdit() or not self.finishMovementConceptEdit() or not self.finishMovementAmountEdit(): return "break"
        if not table.exists(item): return "break"
        identifier, _ = self.movementItem(item)
        editor = self.movementAmountEditors[table]
        editor.delete(0, "end")
        editor.insert(0, table.set(item, "amount"))
        bounds = table.bbox(item, "amount")
        if not bounds: return "break"
        self.movementAmountEdit = (
            editor, table, identifier, item, self.connection)
        x, y, width, height = bounds
        editor.place(x=x, y=y, width=width, height=height)
        editor.focus_set()
        editor.selection_range(0, "end")
        return "break"
