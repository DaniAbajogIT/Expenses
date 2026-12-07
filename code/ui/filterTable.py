import tkinter as tk
from tkinter import font, ttk
from weakref import WeakSet

from createResponsiveToolbar import createResponsiveToolbar
from filterColumn import ColumnFilter
from formatCountSummary import formatCountSummary
from formatAmount import formatAmount
from parseBankAmount import parseBankAmount
from parseBankDate import parseBankDate
from selectColumns import selectColumns


def formatItemSummary(items, shown=None):
    return formatCountSummary((
        ("Items", items),
        ("Shown", shown)))


def formatSelectionSummary(
        selected, amount=None, excluded=0, short=False):
    text = formatCountSummary((
        ("Selected", selected),
        ("Excluded", excluded or None)))
    if amount is not None:
        text += f"  |  Sum: {formatAmount(amount)}"
    return text


TABLE_VISUALIZATION = {
    "alternateRows": True,
    "categoryText": True,
    "categoryCells": False,
    "borders": True,
    "autoFitColumns": "auto",
}
from tableFilterState import TABLE_FILTERS, VISUALIZED_TABLES


def getTableVisualization(widget):
    while widget is not None:
        settings = getattr(widget, "_tableVisualization", None)
        if settings is not None: return settings
        widget = getattr(widget, "master", None)
    return TABLE_VISUALIZATION


def setTableVisualization(owner=None, **settings):
    if owner is None: TABLE_VISUALIZATION.update(settings)
    else: owner._tableVisualization = dict(TABLE_VISUALIZATION, **settings)
    for tableFilter in list(TABLE_FILTERS):
        if tableFilter.table.winfo_exists(): tableFilter.applyVisualization()
    for table in list(VISUALIZED_TABLES):
        if table.winfo_exists(): stripeRows(table)


def getSortKey(value):
    text = str(value).strip()
    if not text: return 3, ""
    try:
        return 0, parseBankDate(text)
    except ValueError:
        pass
    try:
        return 1, parseBankAmount(text)
    except ValueError:
        return 2, text.casefold()


def sizeColumnsToContents(table, titles, rows, minimum=None):
    style = ttk.Style(table)
    cellFont = font.Font(root=table, font=style.lookup("Treeview", "font") or "TkDefaultFont")
    headingFont = font.Font(root=table, font=style.lookup("Treeview.Heading", "font") or "TkHeadingFont")
    for index, (column, title) in enumerate(zip(table["columns"], titles)):
        dataWidth = max((cellFont.measure(str(row[index])) for row in rows if index < len(row)), default=0)
        width = max(headingFont.measure(f"{title} ▾"), dataWidth) + 20
        table.column(column, width=max(150, width), minwidth=max(80, width) if minimum is None else minimum)


class ColumnLines:
    def __init__(self, table):
        self.table = table
        self.lines = []
        self.pending = None
        self.scrollCommand = table.cget("xscrollcommand")
        table.configure(xscrollcommand=self.scroll)
        for event in ("<Configure>", "<Map>", "<ButtonRelease-1>", "<MouseWheel>"):
            table.bind(event, self.schedule, add="+")
        table.bind("<Destroy>", self.destroy, add="+")

    def scroll(self, first, last):
        if self.scrollCommand: self.table.tk.call(self.scrollCommand, first, last)
        self.schedule()

    def schedule(self, event=None):
        if self.pending is None: self.pending = self.table.after_idle(self.draw)

    def destroy(self, event):
        if event.widget is not self.table: return
        VISUALIZED_TABLES.discard(self.table)
        if self.pending is not None:
            self.table.after_cancel(self.pending)
            self.pending = None

    def draw(self):
        self.pending = None
        for line in self.lines: line.place_forget()
        if not getTableVisualization(self.table)["borders"]: return
        if not self.table.winfo_ismapped(): return
        item = ""
        for y in range(min(self.table.winfo_height(), 100)):
            item = self.table.identify_row(y)
            if item: break
        if not item: return
        columns = self.table["displaycolumns"]
        if columns == ("#all",): columns = self.table["columns"]
        positions = []
        for column in columns:
            bounds = self.table.bbox(item, column)
            if not bounds: continue
            x, y, width, _ = bounds
            position = x + width - 1
            if 0 < position < self.table.winfo_width() - 1: positions.append((position, y))
        while len(self.lines) < len(positions):
            self.lines.append(tk.Frame(self.table, background="#e0e5ea", borderwidth=0, width=1, takefocus=0))
        for line, (x, y) in zip(self.lines, positions):
            line.place(x=x, y=y, width=1, height=max(0, self.table.winfo_height() - y - 1))


def stripeRows(table):
    VISUALIZED_TABLES.add(table)
    if not hasattr(table, "_columnLines"):
        table._columnLines = ColumnLines(table)
        table.tag_configure("__stripe_f2f6fa", background="#f2f6fa")
        for background in ("#fbe1e1", "#ddf3dd", "#fff2d6", "white"):
            rgb = table.winfo_rgb(background)
            color = "#{:02x}{:02x}{:02x}".format(*(int(value / 257 * 0.95) for value in rgb))
            table.tag_configure(f"__stripe_{color[1:]}", background=color)
    alternateRows = getTableVisualization(table)["alternateRows"]
    styleName = table.cget("style")
    defaultBackground = ttk.Style(table).lookup(styleName, "background") if alternateRows and styleName else ""
    backgrounds, stripeColors, configured = {}, {}, set()
    for index, item in enumerate(table.get_children()):
        currentTags = tuple(table.item(item, "tags"))
        tags = tuple(tag for tag in currentTags if not tag.startswith("__stripe"))
        desired = tags
        if alternateRows and index % 2:
            background = defaultBackground
            for tag in tags:
                if tag not in backgrounds: backgrounds[tag] = str(table.tag_configure(tag, "background"))
                if backgrounds[tag]:
                    background = backgrounds[tag]
                    break
            background = str(background)
            if background not in stripeColors:
                rgb = table.winfo_rgb(background) if background else None
                stripeColors[background] = ("#{:02x}{:02x}{:02x}".format(
                    *(int(value / 257 * 0.95) for value in rgb)) if rgb else "#f2f6fa")
            color = stripeColors[background]
            stripe = f"__stripe_{color[1:]}"
            if stripe not in configured:
                table.tag_configure(stripe, background=color)
                configured.add(stripe)
            desired += (stripe,)
        if currentTags != desired: table.item(item, tags=desired)
    table._columnLines.schedule()


def boldIncomeRows(table):
    if "type" not in table["columns"]: return
    if not hasattr(table, "_incomeBoldFont"):
        style = ttk.Style(table)
        table._incomeBoldFont = font.Font(
            root=table,
            font=style.lookup("Treeview", "font") or "TkDefaultFont")
        table._incomeBoldFont.configure(weight="bold")
        table.tag_configure("__income_row", font=table._incomeBoldFont)
    for item in table.get_children():
        tags = [tag for tag in table.item(item, "tags")
                if tag != "__income_row"]
        if str(table.set(item, "type")).strip().casefold() in (
                "income", "ingreso"):
            tags.append("__income_row")
        table.item(item, tags=tags)


from manageTableFilterActions1 import TableFilterActions1Mixin
from manageTableFilterActions2 import TableFilterActions2Mixin
from manageTableFilterActions3 import TableFilterActions3Mixin
from manageTableFilterActions4 import TableFilterActions4Mixin

class TableFilter(TableFilterActions1Mixin, TableFilterActions2Mixin, TableFilterActions3Mixin, TableFilterActions4Mixin):
    pass
