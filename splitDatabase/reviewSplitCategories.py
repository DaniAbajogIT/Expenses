class ReviewSplitCategoriesMixin:
    def reviewNewCategories(self):
        categories = sorted(
            self.newCategories, key=str.casefold)
        if not categories:
            messagebox.showinfo(
                "New categories", "There are no new child categories.",
                parent=self.window)
            return
        window = tk.Toplevel(self.window)
        configureToolWindow(window, "Map new child categories", "850x500")
        window.transient(self.window)
        window.grab_set()
        frame = ttk.Frame(window, padding=10)
        frame.pack(fill="both", expand=True)
        table = ttk.Treeview(
            frame, columns=("child", "parent"), show="headings")
        table.heading("child", text="Category Child")
        table.heading("parent", text="Category Parent")
        table.column("child", width=340)
        table.column("parent", width=340)
        table.pack(fill="both", expand=True)
        choices = [row[0] for row in self.connection.execute(
            "SELECT name FROM concepts ORDER BY name")]
        for index, category in enumerate(categories):
            table.insert(
                "", "end", iid=str(index),
                values=(category, self.categoryMappings.get(
                    category, category)))
        tableFilter = TableFilter(frame, table)
        tableFilter.controls.pack_forget()
        tableFilter.load()
        editor = ttk.Combobox(table, values=choices)
        bindCategoryPopup(editor, lambda: choices)
        def edit(event):
            item = table.identify_row(event.y)
            if not item or table.column(
                    table.identify_column(event.x), "id") != "parent":
                return
            return openEdit(item)
        def openEdit(item):
            bounds = table.bbox(item, "parent")
            editor.set(table.set(item, "parent"))
            x, y, width, height = bounds
            editor.place(x=x, y=y, width=width, height=height)
            editor.focus_set()
            editor.editingItem = item
            return "break"
        def save(item):
            child = table.set(item, "child")
            value = editor.get().strip()
            if not value: value = child
            self.categoryMappings[child] = value
            table.set(item, "parent", value)
            editor.place_forget()
            self.recalculate()
            return "break"
        def move(item):
            rows = table.get_children()
            save(item)
            target = nextEditableCell(table, item, "parent", ("parent",), rows, item)
            if target and revealTableCell(table, *target): openEdit(target[0])
            return "break"
        editor.bind("<Return>", lambda event: move(editor.editingItem))
        editor.bind("<KP_Enter>", lambda event: move(editor.editingItem))
        editor.bind("<Tab>", lambda event: move(editor.editingItem))
        bindPopupReturn(editor, lambda: move(editor.editingItem))
        table.bind("<Double-Button-1>", edit)
        ttk.Label(
            frame,
            text="Double-click Category Parent. Changes apply only in the parent database."
        ).pack(anchor="w", pady=(6, 0))
        ttk.Button(
            frame, text="Close", command=window.destroy).pack(
                anchor="e", pady=(6, 0))

    def splitCategory(self, description, fallback=""):
        parent = getattr(self, "splitParentCategories", {}).get(
            description, "")
        if parent:
            return self.categoryMappings.get(parent, parent)
        saved = self.childCategories.get(description, "")
        if saved:
            return self.categoryMappings.get(saved, saved)
        normalized = normalizeConcept(description)
        for pattern, category in getattr(self, "splitCategoryRules", ()):
            if matchesConcept(pattern, normalized):
                return self.categoryMappings.get(category, category)
        return self.categoryMappings.get(fallback, fallback)
