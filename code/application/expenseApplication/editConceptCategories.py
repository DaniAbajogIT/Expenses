class EditConceptCategoriesMixin:
    def matchingCategories(self, text):
        text = text.casefold()
        return sorted((name for name in self.categoryNames if text in name.casefold()),
                      key=lambda name: (not name.casefold().startswith(text), name.casefold(), name))

    def filterCategoryChoices(self, event):
        if event.keysym in ("Return", "KP_Enter", "Escape", "Up", "Down", "Left", "Right", "Tab"): return
        editor = event.widget
        text = editor.get()
        matches = self.matchingCategories(text)
        editor.configure(values=matches if text else ("", *matches))
        if text and matches and matches[0].casefold().startswith(text.casefold()) and event.keysym not in ("BackSpace", "Delete"):
            editor.delete(0, "end")
            editor.insert(0, matches[0])
            editor.selection_range(len(text), "end")
            editor.icursor(len(text))
        if (editor is self.categoryEntry and editor.winfo_manager()
                or self.movementCategoryPopup and self.movementCategoryEdit is not None and self.movementCategoryEdit[0] is editor):
            editor.tk.call("ttk::combobox::Post", editor)

    def resolveCategoryChoice(self, value, initial, allowCreate=False):
        value = value.strip()
        if not value or value == initial: return value
        exact = next((name for name in self.categoryNames if name == value), None)
        matches = self.matchingCategories(value)
        if exact: return exact
        if matches: return matches[0]
        if not normalizeConcept(value):
            messagebox.showerror(
                "Invalid category", "Enter a category containing letters or numbers.",
                parent=self.window)
            return None
        if allowCreate:
            if messagebox.askyesno(
                    "Create category",
                    f'Create the new category "{value}" and assign it to this movement?',
                    parent=self.window):
                return value
            return None
        messagebox.showerror("Invalid category", "Choose an existing category from the list.", parent=self.window)
        return None

    def finishCategoryEdit(self, event=None):
        if not self.categoryEntry.winfo_manager(): return True
        value = self.resolveCategoryChoice(self.categoryValue.get(), self.conceptInitialValue)
        if value is None: return False
        self.categoryValue.set(value)
        if not self.saveCategory(): return False
        self.categoryEntry.tk.call("ttk::combobox::Unpost", self.categoryEntry)
        self.categoryEntry.place_forget()
        self.conceptEditSelection = []
        return True

    def finishCategoryAndMove(self, event=None):
        return self.moveConceptEdit("category")

    def postNextCategoryEditor(self):
        if not self.categoryEntry.winfo_manager(): return
        self.categoryEntry.configure(values=("", *self.categoryNames))
        self.categoryEntry.tk.call(
            "ttk::combobox::Post", self.categoryEntry)
        self.categoryEntry.focus_force()
        self.categoryEntry.selection_range(0, "end")
        self.categoryEntry.icursor("end")

    def cancelCategoryEdit(self, event=None):
        self.categoryValue.set(self.conceptInitialValue)
        self.categoryEntry.tk.call("ttk::combobox::Unpost", self.categoryEntry)
        self.categoryEntry.place_forget()
        self.conceptEditSelection = []
        return "break"

    def categoryFocusOut(self, event):
        self.categoryEntry.after_idle(self.finishCategoryFocus)

    def finishCategoryFocus(self):
        focused = self.window.focus_get()
        if focused is not None and str(focused).startswith(str(self.categoryEntry)): return
        try:
            popup = self.categoryEntry.tk.call(
                "ttk::combobox::PopdownWindow", self.categoryEntry)
            if self.categoryEntry.tk.call(
                    "wm", "state", popup) == "normal":
                return
        except tk.TclError:
            pass
        self.finishCategoryEdit()
