def guardTableEdit(action):
    @wraps(action)
    def finish(view, *args, **kwargs):
        if getattr(view, "committingTableEdit", False): return False
        view.committingTableEdit = True
        try:
            return action(view, *args, **kwargs)
        finally:
            view.committingTableEdit = False
    return finish


def nextEditableCell(
        table, item, column, editable, previousRows, originalItem,
        direction="column"):
    rows = table.get_children()
    if item not in rows:
        later = previousRows[previousRows.index(originalItem) + 1:] if originalItem in previousRows else ()
        item = next((row for row in later if row in rows), None)
        if item is None and originalItem == "__new" and "__new" in rows:
            item = "__new"
        if item is None: return None
        column = None
    display = table["displaycolumns"]
    count = len(table["columns"]) if display == ("#all",) else len(display)
    displayed = [
        table.column(f"#{index}", "id")
        for index in range(1, count + 1)]
    columns = [name for name in displayed if name in editable]
    if not columns: return None
    if direction == "row":
        if item not in rows: return None
        position = rows.index(item) + 1
        if position >= len(rows):
            return (item, column) if item == "__new" else None
        return rows[position], column
    if column in displayed:
        following = [name for name in displayed[displayed.index(column) + 1:] if name in editable]
        if following: return item, following[0]
    if column is None: return item, columns[0]
    position = rows.index(item) + 1
    if position >= len(rows):
        return (item, columns[0]) if item == "__new" else None
    return rows[position], columns[0]


def revealTableCell(table, item, column):
    table.selection_set(item)
    table.focus(item)
    table.see(item)
    if not table.bbox(item, column):
        display = table["displaycolumns"]
        count = len(table["columns"]) if display == ("#all",) else len(display)
        displayed = [table.column(f"#{index}", "id") for index in range(1, count + 1)]
        widths = [table.column(name, "width") for name in displayed]
        offset = sum(widths[:displayed.index(column)])
        if sum(widths): table.xview_moveto(offset / sum(widths))
        table.update_idletasks()
    return item in table.get_children() and bool(table.bbox(item, column))


def bindPopupReturn(editor, action):
    popup = editor.tk.call("ttk::combobox::PopdownWindow", editor)
    listbox = f"{popup}.f.l"
    def finishPopup():
        selected = editor.tk.call(listbox, "curselection")
        if selected: editor.current(int(selected[0]))
        editor.tk.call("ttk::combobox::Unpost", editor)
        editor.focus_set()
        action()
    command = f"{editor.register(finishPopup)}; break"
    for key in ("<Return>", "<KP_Enter>", "<Tab>"): editor.tk.call("bind", listbox, key, command)
