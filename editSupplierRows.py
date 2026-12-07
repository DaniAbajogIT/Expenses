from projectTickets.manageTableEditing import guardTableEdit


class SuppliersViewEditsupplierrows:
    def selectedId(self):
        selection = self.table.selection()
        return (
            int(selection[0]) if selection
            and selection[0] != "__new" else None)

    def editSelection(self, event=None):
        item = next(iter(self.table.selection()), "__new")
        self.startEdit(item)
        return "break"

    def editCell(self, event):
        if self.table.identify_region(event.x, event.y) != "cell":
            return
        if self.table.column(
                self.table.identify_column(event.x), "id") != "supplier":
            return
        self.startEdit(self.table.identify_row(event.y))
        return "break"

    def editNewCell(self, event):
        self.editCell(event)

    def openSupplierTickets(self, event):
        if self.onTicketsOpen is None: return
        if self.table.identify_region(event.x, event.y) != "cell":
            return
        item = self.table.identify_row(event.y)
        column = self.table.column(
            self.table.identify_column(event.x), "id")
        if not item or item == "__new" or column not in (
                "products", "tickets", "items", "spent"):
            return
        supplier = self.table.set(item, "supplier")
        if not supplier:
            return
        self.onTicketsOpen(supplier, column)
        return "break"

    def startEdit(self, item):
        bounds = self.prepareTableEdit(item, "supplier", self.finishEdit)
        if not bounds: return
        self.editor = ttk.Entry(self.table)
        self.editorItem = item
        self.editorColumn = "supplier"
        self.editor.insert(0, self.table.set(item, "supplier"))
        self.bindTableEditor(self.editor, bounds, self.finishEdit, self.cancelEdit)

    def startTableEdit(self, item, column):
        self.startEdit(item)

    @guardTableEdit
    def finishEdit(self, event=None):
        if self.editor is None: return True
        if self.closeUnchangedTableEdit(): return True
        editor = self.editor
        name = editor.get().strip()
        if not name and self.editorItem == "__new":
            self.closeTableEditor()
            return True
        try:
            item = self.editorItem or "__new"
            identifier = saveSupplier(
                self.connection, name,
                None if item == "__new" else int(item))
        except (sqlite3.Error, ValueError) as error:
            messagebox.showerror(
                "Supplier failed", str(error), parent=self)
            editor.focus_set()
            return False
        self.closeTableEditor()
        rows = supplierRows(self.connection)
        row = next(
            row for row in rows if row[0] == identifier)
        if not self.table.exists(str(identifier)):
            self.table.insert(
                "", len(self.table.get_children()) - 1,
                iid=str(identifier),
                values=(
                    row[1], row[2], row[3], row[4],
                    formatAmount(row[5])),
                tags=("supplierRow",))
        else:
            self.table.item(
                str(identifier), values=(
                    row[1], row[2], row[3], row[4],
                    formatAmount(row[5])))
        self.ensureDraftRow()
        self.loadEditedRows()
        self.updateSummary(rows)
        self.scheduleTableChange()
        self.lastTableEditItem = str(identifier)
        return True

    def cancelEdit(self, event=None):
        self.closeTableEditor(restore=True)
        return "break"

    def deleteSelected(self):
        identifier = self.selectedId()
        if identifier is None: return
        name = self.table.set(str(identifier), "supplier")
        if not messagebox.askyesno(
                "Delete supplier",
                f'Delete "{name}"? Existing references will show '
                "Unknown.",
                parent=self):
            return
        self.cancelEdit()
        try:
            deleteSupplier(self.connection, identifier)
        except (sqlite3.Error, ValueError) as error:
            messagebox.showerror(
                "Delete supplier failed", str(error), parent=self)
            return
        self.table.delete(str(identifier))
        self.ensureDraftRow()
        self.loadEditedRows()
        self.updateSummary(supplierRows(self.connection))
        self.scheduleTableChange()

    def openMenu(self, event):
        item = self.table.identify_row(event.y)
        if not item or item == "__new": return
        self.table.selection_set(item)
        menu = tk.Menu(self.table, tearoff=False)
        menu.add_command(
            label="Delete supplier...", command=self.deleteSelected)
        menu.bind("<Unmap>", lambda event: menu.destroy(), add="+")
        menu.post(event.x_root, event.y_root)
        return "break"

    def updateSummary(self, rows):
        self.summary.set(
            f" | Suppliers: {len(rows)}"
            f" | Products: {sum(row[2] for row in rows)}"
            f" | Tickets: {sum(row[3] for row in rows)}"
            f" | Items: {sum(row[4] for row in rows)}"
            " | New row")
