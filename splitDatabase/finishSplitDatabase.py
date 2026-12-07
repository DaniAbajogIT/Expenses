class SaveSplitMixinFinishsplitdatabase:
    def close(self):
        if self.categorySplitAfter is not None:
            try: self.window.after_cancel(self.categorySplitAfter)
            except tk.TclError: pass
            self.categorySplitAfter = None
        if self.temporaryConnection is not None:
            self.temporaryConnection.close()
        self.window.destroy()

    def apply(self):
        if not self.validateSplitCoverage(): return
        if not messagebox.askyesno(
                "Apply split",
                f"Save {len(self.assignments)} detail rows and close the preview?",
                parent=self.window):
            return
        byParent = self.groupSplitAssignments()
        originalConnection = self.connection
        target = self.createSplitTarget(originalConnection)
        if target is None: return
        targetConnection, createdPath = target
        try:
            concepts = dict(targetConnection.execute(
                "SELECT movementId, concept FROM movement_concepts"))
            with targetConnection:
                for movementId, details in byParent.items():
                    self.persistSplitGroup(
                        targetConnection, movementId, details, concepts)
        except (sqlite3.Error, ValueError) as error:
            self.rejectCreatedSplit(
                originalConnection, targetConnection, createdPath, error)
            return
        self.finishSplitApply(
            originalConnection, targetConnection, createdPath)

    def validateSplitCoverage(self):
        if not self.assignments:
            messagebox.showinfo(
                "No split", "Select a child database or add manual splits first.",
                parent=self.window)
            return False
        for parentId, covered in self.covered.items():
            parent = next(
                candidate[0] for candidate in self.previewCandidates
                if candidate[0] and candidate[0][0] == parentId)
            if covered > abs(parent[4]):
                messagebox.showerror(
                    "Split exceeds original",
                    f"Details for #{parent[0]} cannot exceed "
                    f"{formatAmount(abs(parent[4]))}.",
                    parent=self.window)
                return False
        return True

    def rejectCreatedSplit(
            self, originalConnection, targetConnection, createdPath, error):
        messagebox.showerror("Split failed", str(error), parent=self.window)
        self.connection = originalConnection
        if targetConnection is originalConnection: return
        targetConnection.close()
        if createdPath is not None:
            try: createdPath.unlink()
            except OSError: pass

    def finishSplitApply(
            self, originalConnection, targetConnection, createdPath):
        self.connection = originalConnection
        if targetConnection is not originalConnection:
            targetConnection.close()
            try:
                self.onCreateDatabase(createdPath)
            except (sqlite3.Error, OSError, ValueError) as error:
                messagebox.showerror(
                    "Open split database failed", str(error),
                    parent=self.window)
        else:
            self.onChange()
        self.close()
