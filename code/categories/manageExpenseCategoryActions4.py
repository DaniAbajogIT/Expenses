


class ManageExpenseCategoriesMixinActions4Mixin:
    def openDeleteBudgetDialog(self):
        if not self.finishCategoryBudget(): return
        periods = list(self.budgetPeriods)
        if not periods:
            messagebox.showinfo("Delete budget", "There are no budgets to delete.", parent=self.window)
            return
        connection = self.connection
        parent = tk.Toplevel(self.window)
        parent.withdraw()
        parent.title("Delete Budget")
        parent.transient(self.window)
        parent.grab_set()
        frame = ttk.Frame(parent, padding=10)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Budget:").pack(anchor="w")
        choices = [f"{name} ({start or 'From beginning'} - {end or 'Until the end'}) [{identifier}]"
                   for identifier, start, end, name in periods]
        selector = ttk.Combobox(frame, values=choices, state="readonly", width=48)
        selector.pack(fill="x", pady=(2, 8))
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x")

        def delete():
            index = selector.current()
            if index < 0:
                messagebox.showerror("Delete budget", "Select a budget.", parent=parent)
                return
            if self.deleteBudgetPeriod(periods[index], parent, connection): parent.destroy()

        ttk.Button(buttons, text="Delete", command=delete).pack(side="left")
        ttk.Button(buttons, text="Cancel", command=parent.destroy).pack(side="right")
        parent.bind("<Return>", lambda event: delete())
        parent.bind("<Escape>", lambda event: parent.destroy())
        parent.update_idletasks()
        parent.minsize(parent.winfo_reqwidth(), parent.winfo_reqheight())
        scheduleToolWindowPlacement(parent)
        selector.focus_set()
        return parent

    def addCategory(self):
        name = simpledialog.askstring("Add Category", "Category name:", parent=self.window)
        if name is None: return
        return self.addConceptNames([name.strip()])

    def editCategoryColor(self, event):
        item = self.availableConcepts.identify_row(event.y)
        if not item or item == "__new" or self.availableConcepts.identify_column(event.x) != "#2": return
        name = self.availableConcepts.set(item, "name")
        old = self.availableConcepts.set(item, "color")
        return "break" if self.chooseCategoryColor(name, old) else None

    def chooseCategoryColor(self, name, old=None):
        old = old or self.categoryColors.get(name, stableCategoryColor(name))
        selected = colorchooser.askcolor(color=old, title=f"Color for {name}", parent=self.window)
        if not selected[1]: return False
        return self.saveCategoryColor(name, selected[1])

    def saveCategoryColor(self, name, color):
        return saveCategoryColorAction(self, name, color)

    def editCategoryDetails(self, event):
        item = self.availableConcepts.identify_row(event.y)
        if not item or item == "__new": return
        column = self.availableConcepts.column(
            self.availableConcepts.identify_column(event.x), "id")
        if column == "type":
            return self.openCategoryType(item)
        if column == "merged":
            return self.openCategoryMerge(item)
        if column.startswith("budget"):
            return self.editCategoryBudget(event)
        old = self.availableConcepts.set(item, "name")
        name = tk.StringVar(value=old)
        color = tk.StringVar(value=self.categoryColors[old])
        window = tk.Toplevel(self.window)
        scheduleToolWindowPlacement(window)
        window.title(f"Edit {old}")
        window.transient(self.window)
        window.grab_set()
        frame = ttk.Frame(window, padding=10)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Name:").grid(row=0, column=0, sticky="w")
        nameEntry = ttk.Entry(frame, textvariable=name, width=28)
        nameEntry.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(2, 8))
        ttk.Label(frame, text="Color:").grid(row=2, column=0, sticky="w")
        preview = tk.Label(frame, textvariable=color, width=12, relief="solid", background=color.get())
        preview.grid(row=3, column=0, sticky="w", pady=(2, 0))
        def pickColor():
            selected = colorchooser.askcolor(color=color.get(), title=f"Color for {name.get() or old}",
                                             parent=window)
            if selected[1]:
                color.set(selected[1])
                preview.configure(background=selected[1], foreground="white")
        ttk.Button(frame, text="Choose...", command=pickColor).grid(row=3, column=1, padx=(8, 0))
        buttons = ttk.Frame(frame)
        buttons.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        def save():
            new = name.get().strip()
            if new != old and not self.renameCategory(old, new): return
            if not self.saveCategoryColor(new, color.get()): return
            window.destroy()
        ttk.Button(buttons, text="Save", command=save).pack(side="left")
        ttk.Button(buttons, text="Cancel", command=window.destroy).pack(side="right")
        window.bind("<Return>", lambda event: save())
        window.bind("<Escape>", lambda event: window.destroy())
        nameEntry.focus_set()
        nameEntry.selection_range(0, "end")
        return "break"

    def openCategoryType(self, item):
        from filterCategoryPopup import openComboboxPopup
        bounds = self.availableConcepts.bbox(item, "type")
        if not bounds: return "break"
        self.finishCategoryType()
        self.categoryTypeEdit = (
            item, self.availableConcepts.set(item, "name"))
        self.categoryTypeValue.set(
            self.availableConcepts.set(item, "type") or "Variable")
        x, y, width, height = bounds
        self.categoryTypeEditor.place(
            x=x, y=y, width=width, height=height)
        self.categoryTypeEditor.focus_set()
        self.categoryTypeEditor.selection_range(0, "end")
        openComboboxPopup(self.categoryTypeEditor)
        return "break"

    def finishCategoryTypeFocus(self, event=None):
        editor = self.categoryTypeEditor
        if not editor.winfo_manager():
            return
        def finish():
            if not editor.winfo_manager():
                return
            try:
                popup = editor.tk.call(
                    "ttk::combobox::PopdownWindow", editor)
                if editor.tk.call(
                        "wm", "state", popup) == "normal":
                    return
            except tk.TclError:
                pass
            self.finishCategoryType()
        editor.after_idle(finish)

    def moveCategoryTypeEdit(self, event=None):
        from projectTickets.manageTableEditing import nextEditableCell
        if not self.categoryTypeEdit: return "break"
        item, _ = self.categoryTypeEdit
        table = self.availableConcepts
        rows = table.get_children()
        if not self.finishCategoryType(): return "break"
        columns = (
            "name", "type",
            *(column for column in table["columns"]
              if column.startswith("budget")))
        self.openCategoryEditTarget(nextEditableCell(
            table, item, "type", columns, rows, item))
        return "break"

    def finishCategoryType(self, event=None):
        if not self.categoryTypeEditor.winfo_manager():
            return True
        item, category = self.categoryTypeEdit
        typed = self.categoryTypeValue.get().strip()
        matches = [
            value for value in ("Fix", "Variable", "Saved")
            if value.casefold().startswith(typed.casefold())]
        value = (
            matches[0] if len(matches) == 1
            else typed)
        if value not in ("Fix", "Variable", "Saved"):
            messagebox.showerror(
                "Category type",
                "Choose Fix, Variable or Saved.",
                parent=self.window)
            return False
        try:
            with self.connection:
                self.connection.execute(
                    "UPDATE concepts SET categoryType = ? "
                    "WHERE name = ?",
                    (value, category))
        except sqlite3.Error as error:
            messagebox.showerror(
                "Category type", str(error), parent=self.window)
            return False
        self.availableConcepts.set(item, "type", value)
        self.categoryTypes[category] = value
        self.categoryTypeEditor.place_forget()
        self.categoryTypeEdit = None
        self.updateExpenseCategories()
        self.updateMonthlyDetail()
        return True
