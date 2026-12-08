import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace
from showExpenseCategories import SUPERCATEGORIES, supercategoryRows

from formatBudgetDetails import formatBudgetDetails


class BudgetHighlights:
    def __init__(self, view):
        self.view = view
        self.table = view.table
        self.cells = {}
        self.cellState = {}
        self.pending = None
        self.tooltip = None
        self.tooltipLabel = None
        for event in ("<Configure>", "<Map>", "<MouseWheel>", "<ButtonRelease-1>", "<<TreeviewSelect>>"):
            self.table.bind(event, self.schedule, add="+")
        self.table.bind("<Motion>", self.showDetails, add="+")
        self.table.bind("<Leave>", self.hideDetails, add="+")
        self.table.bind("<Unmap>", self.hideDetails, add="+")
        view.bind("<Destroy>", self.destroy, add="+")

    def schedule(self, event=None):
        self.hideDetails()
        if self.pending is None: self.pending = self.table.after_idle(self.draw)

    def redraw(self):
        if self.pending is not None:
            self.table.after_cancel(self.pending)
            self.pending = None
        self.draw()
        self.schedule()

    def destroy(self, event):
        if event.widget is not self.view: return
        if self.pending is not None:
            self.table.after_cancel(self.pending)
            self.pending = None

    def hideDetails(self, event=None):
        if self.tooltip is not None: self.tooltip.withdraw()

    def showDetails(self, event, cell=None):
        x = event.x + (cell.winfo_x() if cell else 0)
        y = event.y + (cell.winfo_y() if cell else 0)
        if self.table.identify_region(x, y) != "cell":
            self.hideDetails()
            return
        item = self.table.identify_row(y)
        columnId = self.table.identify_column(x)
        if not item or not columnId:
            self.hideDetails()
            return
        details = self.view.budgetCellDetails(item, self.table.column(columnId, "id"))
        if details is None:
            self.hideDetails()
            return
        spent, budget = details
        text = formatBudgetDetails(spent, budget)
        if self.tooltip is None:
            self.tooltip = tk.Toplevel(self.table)
            self.tooltip.overrideredirect(True)
            self.tooltipLabel = ttk.Label(self.tooltip, padding=4, relief="solid", justify="left")
            self.tooltipLabel.pack()
        self.tooltipLabel.configure(text=text)
        self.tooltip.update_idletasks()
        root = self.view.winfo_toplevel()
        width, height = root.winfo_screenwidth(), root.winfo_screenheight()
        left, top = root.winfo_rootx() // width * width, root.winfo_rooty() // height * height
        x = max(left, min(event.x_root + 12, left + width - self.tooltip.winfo_reqwidth()))
        y = max(top, min(event.y_root + 12, top + height - self.tooltip.winfo_reqheight()))
        self.tooltip.geometry(f"{x:+d}{y:+d}")
        self.tooltip.deiconify()
        self.tooltip.lift()

    def forward(self, event, cell, kind):
        options = {"x": cell.winfo_x() + event.x, "y": cell.winfo_y() + event.y, "state": event.state}
        if kind == "<MouseWheel>": options["delta"] = event.delta
        self.table.event_generate(kind, **options)
        return "break"

    def openMovements(self, event, cell):
        return self.view.selectCategoryCell(SimpleNamespace(
            x=cell.winfo_x() + event.x, y=cell.winfo_y() + event.y))

    def draw(self):
        self.pending = None
        if not self.table.winfo_ismapped():
            for cell in self.cells.values(): cell.place_forget()
            self.cellState.clear()
            return
        style = ttk.Style(self.table)
        visible = set()
        grouped = {}
        incomes = {
            month: self.view.fullMonthIncome.get(month, income)
            for month, income, _ in self.view.rows}
        for item in self.table.get_children():
            if not self.table.bbox(item): continue
            for column, value in self.view.columnKinds.items():
                if self.view.monthsInRows.get():
                    period, category = self.view.rowKinds.get(item), value
                elif item in self.view.categoryRowIds:
                    period, category = value, self.view.rowKinds.get(item)
                else:
                    continue
                limit = self.view.budgetLimits.get((period, category))
                if limit is None: continue
                values = self.view.categoryRows.get(period, {})
                spent = values.get(category, 0)
                if category in SUPERCATEGORIES:
                    if period not in grouped:
                        grouped[period] = dict(supercategoryRows(
                            [(period, values)], self.view.categoryTypes,
                            self.view.categoryMerges, incomes))[period]
                    spent = grouped[period].get(category, 0)
                if spent <= limit: continue
                bounds = self.table.bbox(item, column)
                if not bounds: continue
                key = (item, column)
                visible.add(key)
                if key not in self.cells:
                    cell = tk.Label(self.table, borderwidth=0, padx=0, anchor="w", foreground="#c86b6b",
                                    font=style.lookup("Treeview", "font") or "TkDefaultFont")
                    for kind in ("<Button-1>", "<ButtonRelease-1>", "<MouseWheel>"):
                        cell.bind(kind, lambda event, cell=cell, kind=kind: self.forward(event, cell, kind))
                    cell.bind("<Double-Button-1>", lambda event, cell=cell: self.openMovements(event, cell))
                    cell.bind("<Motion>", lambda event, cell=cell: self.showDetails(event, cell))
                    cell.bind("<Leave>", self.hideDetails)
                    self.cells[key] = cell
                cell = self.cells[key]
                background = next((
                    self.table.tag_configure(tag, "background")
                    for tag in reversed(self.table.item(item, "tags"))
                    if self.table.tag_configure(
                        tag, "background")), "")
                text = self.table.set(item, column)
                background = (
                    background
                    or style.lookup("Treeview", "background")
                    or "white")
                state = (text, background, *bounds)
                if self.cellState.get(key) != state:
                    cell.configure(text=text, background=background)
                    cell.place(
                        x=bounds[0], y=bounds[1],
                        width=bounds[2], height=bounds[3])
                    self.cellState[key] = state
        for key in self.cells.keys() - visible:
            if key in self.cellState:
                self.cells[key].place_forget()
                self.cellState.pop(key)
