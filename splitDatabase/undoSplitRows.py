class SaveSplitMixinUndosplitrows:
    def undo(self):
        previewParents = {
            int(item) for item in self.parentTable.selection()}
        selectedParents = set()
        selectedParents.update(previewParents)
        selectedParents.update(
            identifier for identifier in self.selectedParentIds
            if self.connection.execute(
                "SELECT 1 FROM decomposition_original_movements "
                "WHERE movementId = ?", (identifier,)).fetchone())
        identifiers = [identifier for identifier in selectedParents
                       if self.connection.execute(
                           "SELECT 1 FROM decomposition_original_movements "
                           "WHERE movementId = ?", (identifier,)).fetchone()]
        previewChanged = any(
            parent and parent[0] in previewParents
            for parent, *_ in self.previewCandidates)
        if not identifiers and not previewChanged:
            messagebox.showinfo(
                "Undo split", "Select an already split movement in Parent Table.",
                parent=self.window)
            return
        if identifiers and not messagebox.askyesno(
                "Undo split",
                f"Restore {len(identifiers)} selected parent movement(s)?",
                parent=self.window): return
        try:
            with self.connection:
                for movementId in identifiers:
                    undoMovementSplit(self.connection, movementId)
        except sqlite3.Error as error:
            messagebox.showerror("Undo failed", str(error), parent=self.window)
            return
        for index in sorted(
                (index for index, candidate in enumerate(
                    self.previewCandidates)
                 if candidate[0] and candidate[0][0] in previewParents
                 and index in self.manualRows), reverse=True):
            self.previewCandidates.pop(index)
            self.manualRows = {
                value - 1 if value > index else value
                for value in self.manualRows if value != index}
            self.included = {
                key - 1 if key > index else key: value
                for key, value in self.included.items() if key != index}
            self.factors = {
                key - 1 if key > index else key: value
                for key, value in self.factors.items() if key != index}
        for index, candidate in enumerate(self.previewCandidates):
            parent = candidate[0]
            if parent and parent[0] in previewParents:
                self.unlinkedDetailKeys.add(tuple(candidate[1:]))
                self.previewCandidates[index] = (None, *candidate[1:])
        self.unlinkedParentIds.update(previewParents | set(identifiers))
        self.selectedParentIds.difference_update(
            previewParents | set(identifiers))
        if identifiers:
            self.onChange()
            self.refreshParentTable()
        else:
            self.recalculate()
