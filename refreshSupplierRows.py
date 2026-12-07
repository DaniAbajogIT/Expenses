class SuppliersViewRefreshsupplierrows:
    def refresh(self, preserveOrder=False):
        if self.editor is not None: return
        currentOrder = [
            int(item) for item in self.table.get_children()
            if item != "__new"]
        self.tableFilter.clear(notify=False)
        rows = supplierRows(self.connection)
        if preserveOrder:
            byId = {row[0]: row for row in rows}
            rows = [
                byId[identifier] for identifier in currentOrder
                if identifier in byId] + [
                    row for row in rows
                    if row[0] not in currentOrder]
        for identifier, name, products, tickets, items, spent in rows:
            self.table.insert(
                "", "end", iid=str(identifier),
                values=(
                    name, products, tickets, items,
                    formatAmount(spent)),
                tags=("supplierRow",))
        self.table.tag_configure(
            "supplierRow", background="#edf7f5")
        self.ensureDraftRow()
        self.loadEditedRows()
        self.updateSummary(rows)
