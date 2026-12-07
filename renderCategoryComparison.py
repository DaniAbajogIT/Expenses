class RenderCategoryComparisonMixin:
    def scheduleMatchButtons(self, delay=0):
        pending = []
        def run():
            token = pending[0]
            self.matchButtonAfter.discard(token)
            if self.window.winfo_exists():
                self.refreshMatchButtons()
        pending.append(self.window.after(delay, run))
        self.matchButtonAfter.add(pending[0])

    def cancelMatchButtonRefresh(self, event=None):
        if event is not None and event.widget is not self.window:
            return
        for token in self.matchButtonAfter:
            try: self.window.after_cancel(token)
            except tk.TclError: pass
        self.matchButtonAfter.clear()

    def colorRow(self, item):
        self.table.item(item, tags=())

    def refreshMatchButtons(self):
        for item, button in tuple(self.matchButtons.items()):
            if not self.table.exists(item):
                button.destroy()
                self.matchButtons.pop(item)
        for item in self.table.get_children():
            parent = self.table.set(item, "parent")
            child = self.table.set(item, "child")
            bounds = self.table.bbox(item, "matchColor")
            button = self.matchButtons.get(item)
            if not parent or not child or not bounds:
                if button: button.place_forget()
                continue
            if button is None:
                button = ttk.Button(
                    self.table, text="Match color",
                    command=lambda selected=item: self.matchColor(selected))
                self.matchButtons[item] = button
            x, y, width, height = bounds
            button.place(x=x + 2, y=y + 1, width=width - 4,
                         height=height - 2)
        self.refreshColorSwatches()

    def refreshColorSwatches(self):
        for key, label in tuple(self.colorSwatches.items()):
            item, _ = key
            if not self.table.exists(item):
                label.destroy()
                self.colorSwatches.pop(key)
        for item in self.table.get_children():
            for source, column in (
                    ("parent", "parentColor"),
                    ("child", "childColor")):
                category = self.table.set(item, source)
                bounds = self.table.bbox(item, column)
                key = (item, source)
                label = self.colorSwatches.get(key)
                if not category or not bounds:
                    if label: label.place_forget()
                    continue
                color = (
                    self.parentColors if source == "parent"
                    else self.childColors).get(category, "")
                if label is None:
                    label = tk.Label(
                        self.table, relief="solid", borderwidth=1,
                        text="")
                    self.colorSwatches[key] = label
                label.configure(background=color or "white")
                x, y, width, height = bounds
                label.place(
                    x=x + max(5, width // 4), y=y + 3,
                    width=max(20, width // 2), height=max(8, height - 6))
