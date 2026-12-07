class PeriodHeader:
    def __init__(self, row, controls, dateLabel, dateRange, summaryLabel, metrics):
        self.row = row
        self.controls = controls
        self.dateLabel = dateLabel
        self.summaryLabel = summaryLabel
        self.metrics = list(metrics.values())
        self.pending = None
        self.fixed = [widget for widget in controls.winfo_children() if widget is not dateLabel]
        self.fixedPadding = {widget: self.padding(widget.pack_info()["padx"]) for widget in self.fixed}
        self.dateTrace = dateRange.trace_add("write", self.schedule)
        self.dateRange = dateRange
        row.bind("<Configure>", self.schedule, add="+")
        for widget in (dateLabel, summaryLabel, *self.metrics):
            widget.bind("<Configure>", self.schedule, add="+")
        row.bind("<Destroy>", self.destroy, add="+")
        self.schedule()

    def padding(self, value):
        if isinstance(value, tuple): return sum(int(part) for part in value)
        return sum(int(part) for part in str(value).split())

    def schedule(self, *args):
        if self.pending is None: self.pending = self.row.after_idle(self.fit)

    def fit(self):
        self.pending = None
        width = self.row.winfo_width()
        if width <= 1: return
        fixedWidth = sum(widget.winfo_reqwidth() + self.fixedPadding[widget]
                         for widget in self.fixed)
        widths = {
            self.dateLabel: self.dateLabel.winfo_reqwidth() + 12,
            self.summaryLabel: self.summaryLabel.winfo_reqwidth(),
            **{widget: widget.winfo_reqwidth() + 8 for widget in self.metrics},
        }
        visible = {widget for widget in widths if widget not in self.metrics or widget.cget("text")}
        total = fixedWidth + 8 + sum(widths[widget] for widget in visible)
        for widget in (self.summaryLabel, self.dateLabel, *reversed(self.metrics)):
            if total <= width: break
            if widget not in visible: continue
            visible.remove(widget)
            total -= widths[widget]
        if self.dateLabel in visible and not self.dateLabel.winfo_manager():
            self.dateLabel.pack(side="left", padx=(0, 12), before=self.fixed[0])
        elif self.dateLabel not in visible and self.dateLabel.winfo_manager():
            self.dateLabel.pack_forget()
        following = None
        for widget in reversed([self.summaryLabel, *self.metrics]):
            if widget in visible:
                if not widget.winfo_manager():
                    options = {"side": "left", "padx": (8, 0) if widget is not self.summaryLabel else 0}
                    if following is not None: options["before"] = following
                    widget.pack(**options)
                following = widget
            elif widget.winfo_manager():
                widget.pack_forget()
    def destroy(self, event):
        if event.widget is not self.row: return
        if self.pending is not None: self.row.after_cancel(self.pending)
        self.dateRange.trace_remove("write", self.dateTrace)
