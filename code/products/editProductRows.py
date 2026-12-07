from projectTickets.manageTableEditing import guardTableEdit
from manageProducts import (
    productMaterialUsageRows, productRows, saveProduct)
from parseBankAmount import parseBankAmount


class EditProductRowsMixin:
    def editSelection(self, event=None):
        item = next(iter(self.table.selection()), "__new")
        self.startEdit(item, "concept")
        return "break"

    def editCell(self, event):
        if self.table.identify_region(event.x, event.y) != "cell":
            return
        self.startEdit(
            self.table.identify_row(event.y),
            self.table.column(
                self.table.identify_column(event.x), "id"))
        return "break"

    def editNewCell(self, event):
        self.editCell(event)

    def startEdit(self, item, column):
        bounds = self.prepareTableEdit(item, column, self.finishEdit)
        if not bounds: return
        self.editor = (
            ttk.Combobox(
                self.table,
                values=(self.suppliers
                        if column == "supplier"
                        else self.units))
            if column in ("supplier", "magnitude")
            else ttk.Entry(self.table))
        self.editor.insert(0, self.table.set(item, column))
        self.editorItem = item
        self.editorColumn = column
        self.bindTableEditor(
            self.editor, bounds, self.finishEdit, self.cancelEdit)
        if column in ("supplier", "magnitude"):
            self.editor.bind(
                "<<ComboboxSelected>>", self.finishEdit)
            bindCategoryPopup(
                self.editor, lambda: tuple(
                    self.suppliers if column == "supplier"
                    else self.units), showMatches=False)

    def cancelPopupSchedule(self, event=None):
        if event is not None and event.widget is not self: return
        if self.popupSchedule is not None:
            try:
                self.after_cancel(self.popupSchedule)
            except tk.TclError:
                pass
            self.popupSchedule = None

    @guardTableEdit
    def finishEdit(self, event=None):
        if self.editor is None: return True
        if self.finishingEdit: return True
        if self.closeUnchangedTableEdit(): return True
        self.finishingEdit = True
        self.cancelPopupSchedule()
        editor, item, column = (
            self.editor, self.editorItem, self.editorColumn)
        original = None
        identifier = None if item == "__new" else int(item)
        value = editor.get().strip()
        self.table.set(item, column, value)
        values = {
            key: self.table.set(item, key)
            for key in self.table["columns"]}
        concept = values["concept"].strip()
        if not concept and item == "__new":
            self.closeTableEditor()
            self.finishingEdit = False
            return True
        try:
            result = self.saveEditedProduct(
                editor, item, column, identifier, concept, values)
            if result is None:
                self.finishingEdit = False
                return False
            identifier, original = result
        except (sqlite3.Error, ValueError) as error:
            messagebox.showerror(
                "Product failed", str(error), parent=self)
            editor.focus_set()
            self.finishingEdit = False
            return False
        self.closeTableEditor()
        if (item == "__new"
                or (original is not None
                    and original.identifier != identifier)):
            product = next(
                product for product in productRows(self.connection)
                if product.identifier == identifier)
            self.insertCreatedProduct(product, item, original)
        else:
            product = next(
                product for product in productRows(self.connection)
                if product.identifier == identifier)
            self.productsById[identifier] = product
            self.table.item(
                item, values=(
                    product.name, product.magnitude,
                    formatAmount(product.unitPriceCents),
                    product.supplier))
            self.loadEditedRows()
        self.scheduleChange()
        self.finishingEdit = False
        self.lastTableEditItem = str(identifier)
        return True

    def saveEditedProduct(
            self, editor, item, column, identifier, concept, values):
        if (column == "supplier" and values["supplier"]
                and values["supplier"].casefold() not in {
                    name.casefold() for name in self.suppliers}
                and not messagebox.askyesno(
                    "Create supplier",
                    f'Create supplier "{values["supplier"]}"?',
                    parent=self)):
            editor.focus_set()
            return None
        updateItems = False
        if column == "magnitude":
            saveUnit(self.connection, values["magnitude"])
            if values["magnitude"].casefold() not in {
                    unit.casefold() for unit in self.units}:
                self.units.append(values["magnitude"])
                self.units.sort(key=str.casefold)
        original = self.productsById.get(identifier)
        if original is not None:
            changed = (
                concept != original.name
                or (values["magnitude"] or "units") != original.magnitude
                or abs(parseBankAmount(values["unitPrice"] or "0"))
                != original.unitPriceCents
                or values["supplier"] != original.supplier)
            usage = productUsageRows(
                self.connection, identifier) if changed else []
            materialUsage = productMaterialUsageRows(
                self.connection, identifier) if changed else []
            if usage or materialUsage:
                choice = self.confirmProductUsage(
                    original, values, usage, materialUsage)
                if choice == "cancel":
                    self.closeTableEditor(restore=True)
                    self.restoreProductItem(item)
                    return None
                if choice == "new": identifier = None
                else: updateItems = choice == "update"
        if values["supplier"]:
            saveSupplier(self.connection, values["supplier"])
            if values["supplier"].casefold() not in {
                    name.casefold() for name in self.suppliers}:
                self.suppliers.append(values["supplier"])
                self.suppliers.sort(key=str.casefold)
        identifier = saveProduct(
            self.connection, concept, values["magnitude"] or "units",
            values["unitPrice"] or "0", values["supplier"],
            identifier, updateItems, True)
        return identifier, original

    def restoreProductItem(self, item):
        if item == "__new":
            self.table.item("__new", values=("", "", "", ""))
            return
        product = self.productsById.get(int(item))
        if product is None: return
        self.table.item(
            item, values=(
                product.name, product.magnitude,
                formatAmount(product.unitPriceCents),
                product.supplier))

    def insertCreatedProduct(self, product, item, original):
        if original is not None and original.identifier != product.identifier:
            self.table.item(
                str(original.identifier),
                values=(
                    original.name, original.magnitude,
                    formatAmount(original.unitPriceCents),
                    original.supplier))
        self.productsById[product.identifier] = product
        if not self.table.exists(str(product.identifier)):
            self.table.insert(
                "", len(self.table.get_children()) - 1,
                iid=str(product.identifier),
                values=(
                    product.name, product.magnitude,
                    formatAmount(product.unitPriceCents),
                    product.supplier),
                tags=("productRow",))
        if item == "__new":
            self.table.item("__new", values=("", "", "", ""))
        self.loadEditedRows()
        self.summary.set(
            f" | Products: {len(self.productsById)}  | New row")
