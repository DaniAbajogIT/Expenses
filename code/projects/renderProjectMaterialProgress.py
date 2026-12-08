from projectTickets.loadProjectData import isProjectPhase


class RenderProjectMaterialProgressMixin:
    def isEditableCell(self, item, column):
        if column not in self.editableColumns: return False
        if item == "__new":
            phase = isProjectPhase(self.table.set(item, "material"))
            if column == "units" and phase: return False
            if (column == "budget"
                    and phase):
                return False
            return (
                column != "progress"
                or phase)
        record = self.materialRecord(item)
        if column == "progress": return isProjectPhase(record.name)
        if column == "budget":
            return (
                record.productId is None
                and not isProjectPhase(record.name))
        if column == "units":
            return (
                record.productId is None
                and not isProjectPhase(record.name))
        return True

    def changeOrder(self, event=None):
        if not self.finishEdit():
            self.orderChoice.set(f"Order{self.appliedOrder}")
            return
        order = materialOrderNames[self.orderChoice.get()]
        if hasattr(self, "saveViewOrder") and not self.saveViewOrder(order):
            self.orderChoice.set(f"Order{self.appliedOrder}")
            return
        self.appliedOrder = order
        self.tableFilter.sortColumn = None
        self.refresh()
        self.scheduleTableChange()

    def scheduleProgressCells(self, event=None):
        if self.progressSchedule is not None:
            self.after_cancel(self.progressSchedule)
        self.progressSchedule = self.after_idle(self.renderProgressCells)

    def renderProgressCells(self):
        self.progressSchedule = None
        if not self.winfo_exists(): return
        if self.editor is not None:
            clearProgressCells(self)
            return
        drawProgressCells(self, ("spentPercent", "progress"))

    def createProgressCell(self, item, column, bounds):
        createProgressCell(self, item, column, bounds, self.startEdit)

    def cancelProgressSchedule(self, event):
        if event.widget is not self or self.progressSchedule is None: return
        self.after_cancel(self.progressSchedule)
        self.progressSchedule = None
