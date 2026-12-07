class DatabaseMergeViewApplydatabasemergeplan:
    def toggleApply(self, event):
        item = self.table.identify_row(event.y)
        if not item: return
        self.table.selection_set(item)
        self.setApply(self.table.set(item, "apply") != "Yes")
        return "break"

    def setApply(self, value):
        for item in self.table.selection():
            if self.actions[int(item)][0] != "Add from child": continue
            self.table.set(item, "apply", "Yes" if value else "No")
        self.updatePlan()

    def updatePlan(self):
        count = sum(
            self.table.set(item, "apply") == "Yes"
            for item in self.table.get_children())
        if hasattr(self, "planSummary"):
            self.planSummary.set(f" |  To add: {count}")

    def plannedAssignments(self, additions):
        assignments = dict(self.childAssignments)
        for movement in additions:
            category = self.proposedCategories.get(movement[0], "")
            if not category: continue
            concept = self.childConcepts.get(movement[0], movement[3])
            assignments[concept] = category
        return assignments

    def apply(self):
        planned = [(self.actions[int(item)][0], self.actions[int(item)][1])
                   for item in self.table.get_children()
                   if self.table.set(item, "apply") == "Yes"]
        additions = [movement for action, movement in planned
                     if action == "Add from child"]
        assignments = self.plannedAssignments(additions)
        parentCategories = {row[0] for row in self.connection.execute(
            "SELECT name FROM concepts")}
        categoryCount = sum(
            name not in parentCategories for name, _ in self.childCategories)
        if not additions and not categoryCount:
            messagebox.showinfo("No changes", "Mark at least one action Apply Yes.",
                                parent=self.window)
            return
        if self.addDirectly:
            if not messagebox.askyesno(
                    "Add to Database",
                    f"Add {len(additions)} child movements and "
                    f"{categoryCount} categories to the Parent database?",
                    parent=self.window):
                return
            try:
                applyDatabaseMerge(
                    self.connection, additions, self.childCategories,
                    assignments, self.childConcepts)
            except (sqlite3.Error, ValueError) as error:
                messagebox.showerror(
                    "Add failed", str(error), parent=self.window)
                return
            self.onChange()
            messagebox.showinfo(
                "Movements added",
                f"Added {len(additions)} movements to the Parent database.",
                parent=self.window)
            self.close()
            return
        currentPath = self.connection.execute(
            "PRAGMA database_list").fetchone()[2]
        initial = (
            f"{Path(currentPath).stem}-merged.sqlite3"
            if currentPath else "merged.sqlite3")
        targetPath = filedialog.asksaveasfilename(
            parent=self.window, title="Create merged database",
            initialfile=initial, defaultextension=".sqlite3",
            filetypes=(("SQLite database", "*.sqlite3"),),
            confirmoverwrite=False)
        if not targetPath: return
        if not messagebox.askyesno(
                "Merge Database",
                f"Add {len(additions)} child movements and "
                f"{categoryCount} categories to a new database?",
                parent=self.window):
            return
        target = None
        try:
            saveDatabase(self.connection, targetPath)
            target = openExistingDatabase(targetPath)
            applyDatabaseMerge(
                target, additions, self.childCategories,
                assignments, self.childConcepts)
        except (OSError, sqlite3.Error, ValueError) as error:
            if target is not None: target.close()
            try: Path(targetPath).unlink(missing_ok=True)
            except OSError: pass
            messagebox.showerror("Merge failed", str(error), parent=self.window)
            return
        target.close()
        if self.onCreateDatabase is not None:
            try:
                self.onCreateDatabase(targetPath)
            except (OSError, sqlite3.Error, ValueError) as error:
                messagebox.showerror(
                    "Open merged database failed", str(error),
                    parent=self.window)
        messagebox.showinfo(
            "Merged database created",
            f"The new database is based on Parent and ready:\n{targetPath}",
            parent=self.window)
        self.close()

    def close(self):
        if self.initialImportAfter is not None:
            try: self.window.after_cancel(self.initialImportAfter)
            except tk.TclError: pass
            self.initialImportAfter = None
        if self.parentConnectionOwned: self.connection.close()
        if self.temporaryConnection is not None: self.temporaryConnection.close()
        self.window.destroy()
