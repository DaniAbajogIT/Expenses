import tkinter as tk


def clearProgressCells(view):
    for cell in view.progressCells:
        cell.destroy()
    view.progressCells = []


def drawProgressCells(view, columns):
    clearProgressCells(view)
    if not view.winfo_exists():
        return
    for item in view.table.get_children():
        if item == "__new":
            continue
        for column in columns:
            bounds = view.table.bbox(item, column)
            if bounds:
                view.createProgressCell(item, column, bounds)


def createProgressCell(view, item, column, bounds, onDoubleClick):
    x, y, width, height = bounds
    if width < 20 or height < 16:
        return
    if view.table.identify_region(x + 1, y + 1) not in (
            "nothing", "", "cell"):
        return
    value = view.table.set(item, column).strip()
    try:
        percentage = max(
            0, float(value.removesuffix("%").replace(",", ".")))
    except ValueError:
        percentage = 0
    overBudget = (
        column in ("spentPercent", "budgetPercent")
        and percentage > 100)
    cell = tk.Canvas(
        view.table, width=width, height=height,
        background="white", highlightthickness=0)
    cell.create_rectangle(
        2, 3, width - 2, height - 3,
        fill="#fde8e7" if overBudget else "#e4eee6",
        outline="#d92d20" if overBudget else "#b7d0bc", width=1)
    fillWidth = max(
        0, (width - 4) * min(percentage, 100) / 100)
    if fillWidth:
        cell.create_rectangle(
            2, 3, 2 + fillWidth, height - 3,
            fill="#d92d20" if overBudget else "#45a85a",
            outline="")
    cell.create_text(
        width // 2, height // 2, text=value,
        fill="#b42318" if overBudget else "#153d20",
        font=("TkDefaultFont", 8, "bold"))
    cell.place(x=x, y=y, width=width, height=height)
    cell.bind(
        "<Button-1>",
        lambda event, selected=item:
            view.table.selection_set(selected))
    cell.bind(
        "<Double-Button-1>",
        lambda event, selected=item, selectedColumn=column:
            onDoubleClick(selected, selectedColumn))
    view.progressCells.append(cell)
    return cell
