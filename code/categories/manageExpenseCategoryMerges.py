class ManageExpenseCategoriesMixinActions5MixinManageexpensecategorymerges:
    def editLegendCategoryColor(self, name):
        self.chooseCategoryColor(name)

    def editLegendCategoryName(self, name):
        new = simpledialog.askstring("Rename category", f"New name for {name}:",
                                     initialvalue=name, parent=self.window)
        if new is not None: self.renameCategory(name, new)

    def editGeneralChartColor(self, kind):
        old = self.monthlyChart.legendColors[kind]
        selected = colorchooser.askcolor(color=old, title=f"Color for {kind.title()}", parent=self.window)
        if not selected[1]: return
        with self.connection:
            self.connection.execute(
                "INSERT INTO app_settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (f"general_color_{kind}", selected[1]))
        self.monthlyChart.setLegendColors({kind: selected[1]})
        self.updateSummary()
        self.applyColorMode()

    def mergeCategory(self):
        selected = self.availableConcepts.selection()
        if not selected or selected[0] == "__new":
            messagebox.showinfo("Merge category", "Select a category first.", parent=self.window)
            return
        member = self.availableConcepts.set(selected[0], "name")
        self.showCategoryMerges = True
        self.loadAvailableConcepts()
        item = next((
            row for row in self.availableConcepts.get_children()
            if self.availableConcepts.set(row, "name") == member),
            selected[0])
        return self.openCategoryMerge(item)

    def unmergeCategory(self):
        selected = self.availableConcepts.selection()
        if not selected or selected[0] == "__new":
            messagebox.showinfo("Unmerge category", "Select a category first.", parent=self.window)
            return
        member = self.availableConcepts.set(selected[0], "name")
        if not self.availableConcepts.set(selected[0], "merged"):
            messagebox.showinfo("Unmerge category", "This category is not merged.", parent=self.window)
            return
        self.clearCategoryMerge(member)

    def categoryMergeChoices(self, member):
        return [
            name for name in self.categoryNames
            if name != member
            and self.categoryMerges.get(name, name) != member]

    def openCategoryMerge(self, item):
        from filterCategoryPopup import openComboboxPopup
        bounds = self.availableConcepts.bbox(item, "merged")
        if not bounds: return "break"
        self.finishCategoryMerge()
        member = self.availableConcepts.set(item, "name")
        self.categoryMergeEdit = (
            item, member)
        self.categoryMergeValue.set(
            self.availableConcepts.set(item, "merged"))
        self.categoryMergeEditor.configure(
            values=tuple(self.categoryMergeChoices(member)))
        x, y, width, height = bounds
        self.categoryMergeEditor.place(
            x=x, y=y, width=width, height=height)
        self.categoryMergeEditor.focus_set()
        self.categoryMergeEditor.selection_range(0, "end")
        openComboboxPopup(self.categoryMergeEditor)
        return "break"

    def finishCategoryMergeFocus(self, event=None):
        editor = self.categoryMergeEditor
        if not editor.winfo_manager(): return
        def finish():
            if not editor.winfo_manager(): return
            try:
                popup = editor.tk.call(
                    "ttk::combobox::PopdownWindow", editor)
                if editor.tk.call(
                        "wm", "state", popup) == "normal":
                    return
            except tk.TclError:
                pass
            self.finishCategoryMerge()
        editor.after_idle(finish)

    def finishCategoryMerge(self, event=None):
        if not self.categoryMergeEditor.winfo_manager():
            return True
        item, member = self.categoryMergeEdit
        text = self.categoryMergeValue.get().strip()
        if not text or text == member:
            self.categoryMergeEditor.place_forget()
            self.categoryMergeEdit = None
            return self.clearCategoryMerge(member)
        choices = self.categoryMergeChoices(member)
        matches = [
            choice for choice in choices
            if choice.casefold().startswith(text.casefold())]
        target = matches[0] if len(matches) == 1 else text
        if target not in choices:
            messagebox.showerror(
                "Merge category",
                "Choose an existing category.",
                parent=self.window)
            return False
        self.categoryMergeEditor.place_forget()
        self.categoryMergeEdit = None
        return self.setCategoryMerge(member, target)

    def moveCategoryMergeEdit(self, event=None):
        if not self.categoryMergeEdit: return "break"
        item, _ = self.categoryMergeEdit
        table = self.availableConcepts
        rows = table.get_children()
        if not self.finishCategoryMerge(): return "break"
        columns = tuple(
            column for column in (
                "name", "type", "merged",
                *(column for column in table["columns"]
                  if column.startswith("budget"))))
        target = nextEditableCell(
            table, item, "merged", columns, rows, item)
        self.openCategoryEditTarget(target)
        return "break"

    def cancelCategoryMerge(self, event=None):
        self.categoryMergeEditor.place_forget()
        self.categoryMergeEdit = None
        return "break"

    def setCategoryMerge(self, member, target, parent=None):
        return setCategoryMergeAction(self, member, target, parent)

    def clearCategoryMerge(self, member):
        return clearCategoryMergeAction(self, member)
