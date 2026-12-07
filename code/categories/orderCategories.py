from filterTable import TableFilter


class CategoryTableFilter(TableFilter):
    def __init__(self, parent, table, application):
        self.application = application
        super().__init__(parent, table)

    def sort(self, column, descending=None):
        return super().sort(column, descending)

    def fitWhenMapped(self, event=None):
        width = self.table.winfo_width()
        if (self.fitted and width == self.fittedWidth
                or self.pendingFit is not None
                or not self.table.winfo_ismapped()):
            return
        self.pendingFit = self.table.after_idle(self.fitColumns)
