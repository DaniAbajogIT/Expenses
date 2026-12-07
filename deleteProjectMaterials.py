class DeleteProjectMaterialsMixin:
    def deleteSelected(self):
        identifiers = [int(item) for item in self.table.selection() if item != "__new"]
        if not identifiers: return
        if not messagebox.askyesno("Delete materials", f"Delete {len(identifiers)} selected material(s)?", parent=self): return
        self.cancelEdit()
        try:
            for identifier in identifiers: deleteMaterial(self.connection, identifier)
        except (sqlite3.Error, ValueError) as error: messagebox.showerror("Delete material failed", str(error), parent=self); return
        self.refresh()
        self.scheduleTableChange()

    def openMenu(self, event):
        item = self.table.identify_row(event.y)
        if not item or item == "__new": return
        if item not in self.table.selection(): self.table.selection_set(item)
        menu = tk.Menu(self.table, tearoff=False)
        menu.add_command(label="Delete material...", command=self.deleteSelected)
        menu.bind("<Unmap>", lambda event: menu.destroy(), add="+")
        menu.post(event.x_root, event.y_root)
        return "break"

    def selectMaterial(self, identifier):
        if identifier is not None and self.table.exists(str(identifier)):
            self.table.selection_set(str(identifier)); self.table.see(str(identifier))
        else: self.table.selection_remove(*self.table.selection())

    def startTableEdit(self, item, column):
        if (column == "budget" and item != "__new"
                and self.materialRecord(item).productId is not None):
            column = "quantity"
        self.startEdit(item, column)
