class ConceptRulesViewManageconceptruleediting:
    def editCategory(self, event):
        if self.table.identify_region(event.x, event.y) != "cell" or self.table.identify_column(event.x) != "#4": return
        item = self.table.identify_row(event.y)
        if not item or not self.currentConnection(): return "break"
        self.table.selection_set(item)
        self.select()
        self.categoryDialog = tk.Toplevel(self.window)
        scheduleToolWindowPlacement(self.categoryDialog)
        self.categoryDialog.title("Rule category")
        self.categoryDialog.transient(self.window)
        self.categoryDialog.grab_set()
        frame = ttk.Frame(self.categoryDialog, padding=10)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Category (blank removes it):").pack(anchor="w")
        self.popupCategory = tk.StringVar(value=self.category.get())
        entry = ttk.Combobox(frame, textvariable=self.popupCategory, values=self.categoryEntry.cget("values"), width=25)
        bindCategoryPopup(
            entry,
            lambda: (row[0] for row in self.connection.execute(
                "SELECT name FROM concepts ORDER BY name")))
        entry.pack(fill="x", pady=6)
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x")
        def accept():
            self.category.set(self.popupCategory.get())
            if self.save(int(item), self.categoryDialog): self.categoryDialog.destroy()
        self.categoryPopupAccept = ttk.Button(buttons, text="Save", command=accept)
        self.categoryPopupAccept.pack(side="left")
        ttk.Button(buttons, text="Cancel", command=self.categoryDialog.destroy).pack(side="right")
        self.categoryDialog.bind("<Return>", lambda event: accept())
        self.categoryDialog.bind("<Escape>", lambda event: self.categoryDialog.destroy())
        entry.focus_set()
        return "break"

    def add(self):
        self.save()

    def update(self):
        selected = self.table.selection()
        if len(selected) != 1:
            messagebox.showinfo("Update rule", "Select one rule to update.", parent=self.window)
            return
        self.save(int(selected[0]))

    def save(self, identifier=None, parent=None):
        if not self.currentConnection(): return False
        parent = parent or self.window
        pattern = self.pattern.get().strip()
        replacement = self.replacement.get().strip() or pattern
        category = self.category.get().strip()
        if not normalizeConcept(pattern) or not normalizeConcept(replacement) or (category and not normalizeConcept(category)):
            messagebox.showerror("Invalid rule", "Enter a pattern, reduced concept and category containing letters or numbers.", parent=parent)
            return False
        for existingId, existing in self.connection.execute("SELECT id, pattern FROM concept_reduction_rules"):
            if existingId != identifier and normalizeConcept(existing) == normalizeConcept(pattern):
                messagebox.showerror("Invalid rule", "This pattern already exists.", parent=parent)
                return False
        if category:
            category = next((name for name, in self.connection.execute("SELECT name FROM concepts")
                             if normalizeConcept(name) == normalizeConcept(category)), category)
        try:
            with self.connection:
                if category: self.connection.execute("INSERT OR IGNORE INTO concepts (name) VALUES (?)", (category,))
                if identifier is None:
                    self.connection.execute("INSERT INTO concept_reduction_rules (pattern, replacement, category) VALUES (?, ?, ?)", (pattern, replacement, category))
                else:
                    self.connection.execute("UPDATE concept_reduction_rules SET pattern = ?, replacement = ?, category = ? WHERE id = ?", (pattern, replacement, category, identifier))
        except sqlite3.Error as error:
            messagebox.showerror("Rule failed", str(error), parent=parent)
            return False
        self.pattern.set("")
        self.replacement.set("")
        self.category.set("")
        self.load()
        self.onChange()
        return True

    def delete(self):
        if not self.currentConnection(): return
        selected = self.table.selection()
        if not selected:
            messagebox.showinfo("Delete rules", "Select rules to delete.", parent=self.window)
            return
        if not messagebox.askyesno("Delete rules", f"Delete {len(selected)} reduction rules?", parent=self.window): return
        try:
            with self.connection:
                self.connection.executemany("DELETE FROM concept_reduction_rules WHERE id = ?", ((int(item),) for item in selected))
        except sqlite3.Error as error:
            messagebox.showerror("Rule failed", str(error), parent=self.window)
            return
        self.load()
        self.onChange()
