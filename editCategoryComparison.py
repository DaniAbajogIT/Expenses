class EditCategoryComparisonMixin:
    def editCell(self, event):
        if self.table.identify_region(event.x, event.y) != "cell": return
        item = self.table.identify_row(event.y)
        column = self.table.column(
            self.table.identify_column(event.x), "id")
        if not item or column not in ("parent", "child"): return
        return self.editCellAt(item, column)

    def editCellAt(self, item, column):
        bounds = self.table.bbox(item, column)
        if not bounds: return
        values = self.childColors if column == "parent" else self.parentColors
        self.editorValues = tuple(values)
        self.editSession = (item, column, self.table.set(item, column))
        self.editor.configure(
            values=tuple(values), state="normal")
        self.editor.set(self.table.set(item, column))
        x, y, width, height = bounds
        self.editor.place(x=x, y=y, width=width, height=height)
        self.editor.focus_set()
        self.editor.selection_range(0, "end") if column == "parent" else None
        return "break"

    def saveEdit(self, event=None):
        if self.editSession is None: return
        item, column, old = self.editSession
        value = self.editor.get().strip()
        self.editSession = None
        self.editor.place_forget()
        if column == "parent":
            if value and value not in self.parentColors:
                self.newParentCategories.add(value)
        elif value and value not in self.childColors:
            self.newChildCategories.add(value)
        self.table.set(item, column, value)
        if column == "child":
            for other in self.table.get_children():
                if other != item and self.table.set(other, "child") == value:
                    self.table.set(other, "child", "")
                    self.table.set(other, "matchColor", "")
                    if not self.table.set(other, "parent"):
                        self.table.delete(other)
        self.colorRow(item)
        self.refreshMatchButtons()
        for other in tuple(self.table.get_children()):
            if not self.table.set(other, "parent") and not self.table.set(other, "child"):
                self.table.delete(other)
        self.tableFilter.load()
        return "break"

    def moveEdit(self, event=None):
        if self.editSession is None: return "break"
        item, column, _ = self.editSession
        rows = self.table.get_children()
        self.saveEdit()
        target = nextEditableCell(
            self.table, item, column, ("parent", "child"), rows, item)
        if target and revealTableCell(self.table, *target): self.editCellAt(*target)
        return "break"

    def cancelEdit(self, event=None):
        self.editSession = None
        self.editor.place_forget()
        return "break"

    def positionMatchButtons(self, event=None):
        self.scheduleMatchButtons()

    def clickMatchColor(self, event):
        if self.table.identify_region(event.x, event.y) != "cell": return
        if self.table.column(
                self.table.identify_column(event.x), "id") != "matchColor":
            return
        item = self.table.identify_row(event.y)
        if item: self.matchColor(item)
        return "break"

    def matchColor(self, item):
        if self.childConnection is None: return
        child = self.table.set(item, "child")
        parent = self.table.set(item, "parent")
        if not child or not parent: return
        parentColor = self.parentColors.get(parent, "")
        childColor = self.childColors.get(child, "")
        if parentColor:
            self.pendingColors[child] = parentColor
            self.childColors[child] = parentColor
        elif childColor:
            self.pendingParentColors[parent] = childColor
            self.parentColors[parent] = childColor
        self.colorRow(item)
        self.refreshColorSwatches()
