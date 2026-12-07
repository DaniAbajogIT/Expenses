import tkinter as tk
from tkinter import font, ttk
from weakref import WeakKeyDictionary, WeakSet
from manageWidgetCallbacks import cancelWidgetAfter


class ResponsiveToolbar:
    def __init__(self, parent, packOptions):
        self.controls = ttk.Frame(parent)
        self.controls.pack(fill="x", **packOptions)
        self.rows = []
        self.options = WeakKeyDictionary()
        self.bound = WeakSet()
        self.variables = set()
        self.pending = None
        self.lastLayout = None
        self.variableCallback = self.controls.register(
            lambda *_: self.schedule())
        self.controls.naturalWidth = self.naturalWidth
        self.controls.bind("<Configure>", self.schedule, add="+")
        self.controls.bind("<Destroy>", self.destroy, add="+")
        self.schedule()

    def schedule(self, event=None):
        if self.pending is None:
            self.pending = self.controls.after_idle(self.reflow)

    def bindChildren(self, parentWidget):
        for widget in parentWidget.winfo_children():
            if widget not in self.bound:
                for event in ("<Configure>", "<Map>", "<Unmap>"):
                    widget.bind(event, self.schedule, add="+")
                self.bound.add(widget)
            if isinstance(widget, ttk.Label):
                variable = str(widget.cget("textvariable"))
                if variable and variable not in self.variables:
                    self.controls.tk.call(
                        "trace", "add", "variable", variable,
                        "write", self.variableCallback)
                    self.variables.add(variable)
            self.bindChildren(widget)

    def padding(self, value):
        if isinstance(value, tuple):
            return sum(int(part) for part in value)
        parts = str(value).split()
        return sum(int(part) for part in parts) if parts else 0

    def labelWidth(self, widget):
        variable = widget.cget("textvariable")
        if variable and widget.tk.call("info", "exists", variable):
            text = widget.getvar(variable)
        else:
            text = widget.cget("text") if not variable else ""
        name = widget.cget("font") or ttk.Style(widget).lookup(
            widget.cget("style") or "TLabel", "font") or "TkDefaultFont"
        textFont = font.Font(root=widget, font=name)
        return max(
            (textFont.measure(line) for line in str(text).split("\n")),
            default=0) + 8

    def widgets(self):
        widgets = []
        for child in self.controls.pack_slaves():
            widgets.extend(
                child.pack_slaves() if child in self.rows else [child])
        return widgets

    def naturalWidth(self):
        widgets = self.widgets()
        return sum(
            max(widget.winfo_reqwidth(), self.labelWidth(widget))
            if isinstance(widget, ttk.Label)
            else widget.winfo_reqwidth()
            for widget in widgets) + sum(
                self.padding(
                    self.options[widget]["padx"]
                    if widget in self.options
                    else widget.pack_info()["padx"])
                for widget in widgets)

    def buildGroups(self, width, widgets):
        compact = self.naturalWidth() > width
        groups = [[]]
        used = 0
        for widget in widgets:
            info = self.options[widget]
            padx = min(self.padding(info["padx"]), 2) if compact else self.padding(info["padx"])
            if isinstance(widget, ttk.Label):
                self.updateLabelWrap(widget, width, padx)
            size = widget.winfo_reqwidth() + padx
            if groups[-1] and used + size > width:
                groups.append([])
                used = 0
            groups[-1].append(widget)
            used += size
        return compact, groups

    def updateLabelWrap(self, widget, width, padx):
        originalWrap = getattr(widget, "_toolbarWrap", None)
        if originalWrap is None:
            originalWrap = widget.cget("wraplength")
            widget._toolbarWrap = originalWrap
        limit = max(1, width - padx)
        textWidth = self.labelWidth(widget)
        desiredWrap = limit if textWidth > limit else originalWrap
        if str(widget.cget("wraplength")) != str(desiredWrap):
            widget.configure(wraplength=desiredWrap)

    def rememberOptions(self, widgets):
        for widget in widgets:
            if widget not in self.options:
                self.options[widget] = {
                    key: value for key, value in
                    widget.pack_info().items() if key != "in"}

    def applyLayout(self, compact, groups):
        while len(self.rows) < len(groups):
            row = ttk.Frame(self.controls)
            row.lower()
            self.rows.append(row)
        for row, group in zip(self.rows, groups):
            if not row.winfo_manager(): row.pack(fill="x")
            for index, widget in enumerate(group):
                info = dict(self.options[widget])
                if compact and self.padding(info["padx"]):
                    info["padx"] = (2, 0)
                if str(widget.pack_info()["in"]) != str(row):
                    following = next((
                        item for item in group[index + 1:]
                        if str(item.pack_info()["in"]) == str(row)),
                        None)
                    if following is not None: info["before"] = following
                    widget.pack(in_=row, **info)
                else:
                    widget.pack_configure(**info)
        for row in self.rows[len(groups):]:
            if row.winfo_manager(): row.pack_forget()

    def reflow(self):
        self.pending = None
        self.bindChildren(self.controls)
        if self.controls.grid_slaves(): return
        width = self.controls.winfo_width()
        if width <= 1: return
        widgets = self.widgets()
        if not widgets: return
        self.rememberOptions(widgets)
        compact, groups = self.buildGroups(width, widgets)
        layout = (compact, tuple(tuple(group) for group in groups))
        if layout == self.lastLayout and all(
                str(widget.pack_info()["in"]) == str(row)
                for row, group in zip(self.rows, groups)
                for widget in group):
            return
        self.lastLayout = layout
        self.applyLayout(compact, groups)

    def destroy(self, event):
        if event.widget is not self.controls: return
        self.pending = cancelWidgetAfter(
            self.controls, self.pending)
        for variable in self.variables:
            self.controls.tk.call(
                "trace", "remove", "variable", variable,
                "write", self.variableCallback)


def createResponsiveToolbar(parent, **packOptions):
    return ResponsiveToolbar(parent, packOptions).controls
