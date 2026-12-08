import sqlite3
from tkinter import messagebox, ttk

from manageProjects import enableProjectBudget, saveMaterial, saveMaterialOrder
from projectTickets.bindSearchPopup import bindSearchPopup
from projectTickets.loadProjectData import isProjectPhase
from projectTickets.manageTableEditing import guardTableEdit
from projectTickets.showProgressCells import clearProgressCells


class EditProjectMaterialsMixin:
    def editNewAt(self, event):
        if self.table.identify_region(event.x, event.y) != "cell":
            return
        item = self.table.identify_row(event.y)
        if item != "__new": return
        column = self.table.column(
            self.table.identify_column(event.x), "id")
        if self.isEditableCell(item, column):
            self.startEdit(item, column)
            return "break"

    def editAt(self, event):
        if self.table.identify_region(event.x, event.y) != "cell": return
        item = self.table.identify_row(event.y)
        column = self.table.column(self.table.identify_column(event.x), "id")
        if item != "__new" and column == "lines" and self.onOpenTickets is not None:
            self.onOpenTickets(int(item))
            return "break"
        if column in self.editableColumns:
            self.startEdit(item, column)
        return "break"

    def editSelection(self, event=None):
        selection = self.table.selection()
        self.startEdit(selection[0] if selection else "__new", "material")
        return "break"

    def createNewMaterial(self):
        if not self.finishEdit(): return
        self.table.see("__new")
        self.startEdit("__new", "material")

    def startMaterialDrag(self, event):
        if self.appliedOrder != "ByTime": return
        item = self.table.identify_row(event.y)
        if not item or item == "__new": return
        self.draggedMaterial = item
        self.dragMaterialY = event.y
        self.dragMaterialMoved = False
        self.table.selection_set(item)

    def dragMaterial(self, event):
        if self.draggedMaterial is None or abs(event.y - self.dragMaterialY) < 4: return
        target = self.table.identify_row(event.y)
        if target == "__new": target = next(reversed(tuple(item for item in self.table.get_children() if item != "__new")), None)
        identifiers = list(item for item in self.table.get_children() if item != "__new")
        if not target or target == self.draggedMaterial or self.draggedMaterial not in identifiers or target not in identifiers: return
        self.table.move(self.draggedMaterial, "", identifiers.index(target))
        self.dragMaterialMoved = True
        return "break"

    def finishMaterialDrag(self, event=None):
        if not self.dragMaterialMoved: self.draggedMaterial = None; return
        identifiers = [item for item in self.table.get_children() if item != "__new"]
        self.draggedMaterial = None
        self.dragMaterialMoved = False
        try: saveMaterialOrder(self.connection, self.projectId, identifiers)
        except (sqlite3.Error, ValueError) as error: messagebox.showerror("Material order failed", str(error), parent=self); self.refresh(); return
        self.scheduleTableChange()
        return "break"

    def startEdit(self, item, column):
        if not item or not self.isEditableCell(item, column): return
        bounds = self.prepareTableEdit(item, column, self.finishEdit)
        if not bounds: return
        clearProgressCells(self)
        if (item == "__new" and column != "material"
                and not self.table.set(item, "material")):
            messagebox.showwarning(
                "Material required",
                "Enter the Material name first.",
                parent=self)
            column = "material"
            bounds = self.table.bbox(item, column)
            self.originalTableCell = (item, column, self.table.set(item, column))
        if not bounds: return
        if column == "material":
            editor = ttk.Combobox(
                self.table, values=tuple(self.productByChoice))
        else:
            editor = ttk.Entry(self.table)
        text = self.table.set(item, column)
        if item != "__new" and column == "material":
            text = self.materialRecord(item).name
            self.originalTableCell = (item, column, text)
        editor.insert(0, text)
        self.editor, self.editorItem, self.editorColumn = editor, item, column
        self.bindTableEditor(editor, bounds, self.finishEdit, self.cancelEdit)
        if column == "material":
            bindSearchPopup(
                editor,
                lambda: tuple(self.productByChoice))

    @guardTableEdit
    def finishEdit(self, event=None):
        if self.editor is None or self.finishingEdit: return True
        if self.closeUnchangedTableEdit():
            self.scheduleProgressCells()
            return True
        self.finishingEdit = True
        editor, item, column = self.editor, self.editorItem, self.editorColumn
        value = editor.get().strip()
        try:
            values = {key: self.table.set(item, key) for key in self.table["columns"]}
            values[column] = value
            if item == "__new" and not values["material"]: self.cancelEdit(); return True
            identifier = None if item == "__new" else int(item)
            record = (
                self.materialRecord(item)
                if identifier is not None else None)
            linked = record.productId if record else None
            if record is not None and column != "material":
                values["material"] = record.name
            if column == "material":
                product = (
                    self.productByChoice.get(value)
                    or self.productByName.get(value.casefold()))
                linked = product.identifier if product else None
                values["material"] = product.name if product else value
                if product is not None:
                    values["units"] = product.magnitude
            if identifier is None:
                values["quantity"] = values["quantity"] or "1"
                values["units"] = values["units"] or "units"
            identifier = saveMaterial(
                self.connection, self.projectId, values["material"],
                productId=linked,
                totalUnits=(
                    "" if isProjectPhase(values["material"])
                    else values["quantity"]),
                unit=values["units"],
                identifier=identifier, budget=values["budget"],
                days=(
                    values["quantity"]
                    if isProjectPhase(values["material"])
                    else None),
                automaticBudget=(
                    True if linked is not None
                    and column in ("material", "quantity") else None),
                clearProduct=column == "material" and linked is None,
                progress=(values["progress"].rstrip("%") or "0") if column == "progress" else None)
            enableProjectBudget(self.connection, self.projectId)
        except (sqlite3.Error, ValueError) as error:
            messagebox.showerror("Material failed", str(error), parent=self)
            editor.focus_set()
            self.finishingEdit = False
            return False
        self.closeTableEditor()
        self.finishingEdit = False
        self.refresh()
        self.selectMaterial(str(identifier))
        self.lastTableEditItem = str(identifier)
        self.scheduleTableChange()
        return True

    def materialRecord(self, item):
        return next(row for row in materialRows(self.connection, self.projectId) if str(row.identifier) == item)

    def cancelEdit(self, event=None):
        self.closeTableEditor(restore=True)
        self.finishingEdit = False
        self.scheduleProgressCells()
        return "break"
