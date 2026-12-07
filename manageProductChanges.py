class ManageProductChangesMixin:
    def scheduleChange(self):
        self.scheduleTableChange()

    def confirmProductUsage(
            self, product, values, usage, materialUsage=()):
        return showProductEditImpactDecision(
            self, product, values, usage, materialUsage)

    def openMenu(self, event):
        item = self.table.identify_row(event.y)
        if not item or item == "__new": return
        if item not in self.table.selection():
            self.table.selection_set(item)
        menu = tk.Menu(self.table, tearoff=False)
        menu.add_command(
            label="Delete product...", command=self.deleteSelected)
        menu.bind("<Unmap>", lambda event: menu.destroy(), add="+")
        menu.post(event.x_root, event.y_root)
        return "break"

    def cancelEdit(self, event=None):
        self.cancelPopupSchedule()
        item = self.editorItem
        self.closeTableEditor(restore=True)
        if item not in (None, "__new"): self.restoreProductItem(item)
        return "break"
