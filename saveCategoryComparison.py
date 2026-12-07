class SaveCategoryComparisonMixin:
    def accept(self):
        if (not self.newParentCategories and not self.newChildCategories
                and not self.pendingColors and not self.pendingParentColors):
            messagebox.showinfo(
                "Accept", "There are no new parent categories.",
                parent=self.window)
            return
        try:
            with self.connection:
                self.connection.executemany(
                    "INSERT OR IGNORE INTO concepts (name) VALUES (?)",
                    ((name,) for name in sorted(self.newParentCategories)))
                self.connection.executemany(
                    "UPDATE concepts SET color = ? WHERE name = ?",
                    ((color, name) for name, color
                     in self.pendingParentColors.items()))
            if self.newChildCategories or self.pendingColors:
                with self.childConnection:
                    self.childConnection.executemany(
                        "INSERT OR IGNORE INTO concepts (name) VALUES (?)",
                        ((name,) for name in sorted(
                            self.newChildCategories)))
                    self.childConnection.executemany(
                        "UPDATE concepts SET color = ? WHERE name = ?",
                        ((color, name) for name, color
                         in self.pendingColors.items()))
        except sqlite3.Error as error:
            messagebox.showerror(
                "Accept failed", str(error), parent=self.window)
            return
        count = len(self.newParentCategories)
        childCount = len(self.newChildCategories)
        colors = len(self.pendingColors)
        parentColors = len(self.pendingParentColors)
        self.newParentCategories.clear()
        self.newChildCategories.clear()
        self.pendingColors.clear()
        self.pendingParentColors.clear()
        self.onChange()
        if self.childConnection is not self.connection:
            workspace = getattr(self.onChange, "__self__", None)
            if workspace is not None and hasattr(
                    workspace, "tabWorkspace"):
                owner = workspace.tabWorkspace or workspace
                for application in getattr(
                        owner, "databaseApplications", {}).values():
                    if application.connection is self.childConnection:
                        application.refresh()
        self.refresh()
        messagebox.showinfo(
            "Changes accepted",
            f"Added {count} parent category(s) and {childCount} child "
            f"category(s). Updated {parentColors} parent and {colors} child color(s).",
            parent=self.window)
        self.close()

    def close(self):
        if self.ownedConnection is not None: self.ownedConnection.close()
        self.window.destroy()
