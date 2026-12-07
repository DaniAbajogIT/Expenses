from functools import wraps
import tkinter as tk
from tkinter import ttk

from filterCategoryPopup import finishPopupFocus
from projectTickets.navigateTableCells import (
    bindPopupReturn, nextEditableCell, revealTableCell)










class TableEditing:
    def prepareTableEdit(self, item, column, finish):
        if not item: return None
        if (self.editor is not None and self.editorItem == item
                and getattr(self, "editorColumn", None) == column):
            self.editor.focus_set()
            return None
        if not finish() or not self.table.exists(item): return None
        bounds = self.table.bbox(item, column)
        if bounds:
            self.originalTableCell = (item, column, self.table.set(item, column))
        return bounds

    def bindTableEditor(self, editor, bounds, finish, cancel):
        x, y, width, height = bounds
        editor.place(x=x, y=y, width=width, height=height)
        def commit(event=None):
            if self.editor is editor: return finish()
        def finishReturn(event):
            if isinstance(editor, ttk.Combobox):
                self.selectPopupSuggestion(editor)
            self.moveTableEdit(
                lambda: finish(event),
                "row" if event.keysym in ("Return", "KP_Enter") else "column")
            return "break"
        editor.bind("<Return>", finishReturn)
        editor.bind("<KP_Enter>", finishReturn)
        editor.bind("<Tab>", finishReturn)
        editor.bind("<Escape>", cancel)
        if isinstance(editor, ttk.Combobox):
            self.bindTablePopupReturn(editor, finish)
            def finishFocus():
                self.tableFocusSchedule = None
                if self.editor is editor: finishPopupFocus(editor, commit)
            def scheduleFocus(event):
                if getattr(self, "committingTableEdit", False): return
                self.cancelTableFocus()
                self.tableFocusSchedule = self.after_idle(finishFocus)
            editor.bind("<FocusOut>", scheduleFocus)
            editor.bind("<Destroy>", lambda event: self.cancelTableFocus())
        else:
            editor.bind("<FocusOut>", commit)
        editor.focus_set()
        editor.selection_range(0, "end")

    def selectPopupSuggestion(self, editor):
        try:
            popup = editor.tk.call(
                "ttk::combobox::PopdownWindow", editor)
            if editor.tk.call("wm", "state", popup) != "normal":
                return
            listbox = f"{popup}.f.l"
            selected = editor.tk.call(listbox, "curselection")
            if selected: editor.current(int(selected[0]))
        except tk.TclError:
            pass

    def moveTableEdit(self, finish, direction="column"):
        item, column = self.editorItem, self.editorColumn
        previousRows = self.table.get_children()
        self.lastTableEditItem = item
        if not finish(): return
        self.moveSavedTableEdit(
            item, column, previousRows, direction)

    def moveSavedTableEdit(
            self, item, column, previousRows, direction="column"):
        target = nextEditableCell(
            self.table, self.lastTableEditItem, column,
            getattr(self, "navigationColumns", self.editableColumns),
            previousRows, item, direction)
        if target and direction == "row" and hasattr(
                self, "isEditableCell"):
            rows = self.table.get_children()
            rowPosition = rows.index(target[0])
            for row in rows[rowPosition:]:
                if self.isEditableCell(row, column):
                    target = (row, column)
                    break
            else:
                target = None
        draftEntryColumn = getattr(
            self, "draftEntryColumn", None)
        if (target and target[0] == "__new"
                and draftEntryColumn
                and target[1] != draftEntryColumn
                and not self.table.set("__new", draftEntryColumn)):
            target = ("__new", draftEntryColumn)
        if target and revealTableCell(self.table, *target): self.startTableEdit(*target)

    def bindTablePopupReturn(self, editor, finish):
        popup = editor.tk.call("ttk::combobox::PopdownWindow", editor)
        listbox = f"{popup}.f.l"
        def finishPopup(keysym):
            if self.editor is not editor: return "break"
            selected = editor.tk.call(listbox, "curselection")
            if not selected:
                editor.tk.call("ttk::combobox::Unpost", editor)
                event = tk.Event()
                event.keysym = keysym
                self.moveTableEdit(
                    lambda: finish(event),
                    "row" if keysym in ("Return", "KP_Enter") else "column")
                return "break"
            item, column = self.editorItem, self.editorColumn
            previousRows = self.table.get_children()
            self.lastTableEditItem = item
            editor.current(int(selected[0]))
            editor.tk.call("ttk::combobox::Unpost", editor)
            editor.focus_set()
            self.keyboardPopupSelection = True
            try:
                editor.event_generate("<<ComboboxSelected>>")
            finally:
                self.keyboardPopupSelection = False
            if self.editor is None:
                self.moveSavedTableEdit(
                    item, column, previousRows,
                    "row" if keysym in ("Return", "KP_Enter") else "column")
            return "break"
        command = f"{editor.register(finishPopup)} %K; break"
        for key in ("<Return>", "<KP_Enter>", "<Tab>"): editor.tk.call("bind", listbox, key, command)

    def startTableEdit(self, item, column):
        self.startEdit(item, column)

    def closeUnchangedTableEdit(self):
        if self.editor is None or self.editorItem == "__new": return False
        if self.editor.get().strip() != self.table.set(self.editorItem, self.editorColumn).strip():
            return False
        self.lastTableEditItem = self.editorItem
        self.closeTableEditor()
        return True

    def closeTableEditor(self, restore=False):
        self.cancelTableFocus()
        editor = self.editor
        self.editor = self.editorItem = self.editorColumn = None
        original = getattr(self, "originalTableCell", None)
        self.originalTableCell = None
        if restore and original is not None:
            item, column, value = original
            if self.table.exists(item): self.table.set(item, column, value)
        if editor is not None: editor.destroy()

    def cancelTableFocus(self):
        schedule = getattr(self, "tableFocusSchedule", None)
        if schedule is not None: self.after_cancel(schedule)
        self.tableFocusSchedule = None

    def scheduleTableChange(self):
        if not getattr(self, "trackingTableChanges", False):
            self.bind("<Destroy>", self.cancelTableChange, add="+")
            self.trackingTableChanges = True
        if getattr(self, "tableChangeSchedule", None) is None:
            self.tableChangeSchedule = self.after_idle(self.notifyTableChange)

    def notifyTableChange(self):
        self.tableChangeSchedule = None
        self.onChange()

    def cancelTableChange(self, event):
        if event.widget is not self: return
        schedule = getattr(self, "tableChangeSchedule", None)
        if schedule is not None: self.after_cancel(schedule)
        self.tableChangeSchedule = None

    def ensureDraftRow(self, values=None):
        if values is None: values = ("",) * len(self.table["columns"])
        self.tableFilter.pinnedItems.add("__new")
        if self.table.exists("__new"):
            self.table.item("__new", values=values, tags=("__new_row",))
            self.table.move("__new", "", "end")
        else:
            self.table.insert(
                "", "end", iid="__new", values=values, tags=("__new_row",))
        self.table.tag_configure("__new_row", background="#eef6ee")

    def loadEditedRows(self):
        # Detached filtered rows must remain in the next filter snapshot.
        visible = set(self.table.get_children())
        for index, item in enumerate(self.tableFilter.items):
            if item not in visible and self.table.exists(item):
                self.table.move(item, "", index)
        self.tableFilter.load()

from projectTickets.navigateTableCells import (
    bindPopupReturn, guardTableEdit, nextEditableCell, revealTableCell)
from bindModuleFunctions import bindModuleFunctions
bindModuleFunctions(globals(), ['guardTableEdit', 'nextEditableCell', 'revealTableCell', 'bindPopupReturn'])
