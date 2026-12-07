import tkinter as tk
from tkinter import ttk

from createChartControls import bindToolbarFocus


class ChartHeader:
    def __init__(self, notebook):
        self.notebook = notebook
        self.panels = {}
        self.pending = None
        self.closed = False
        notebook.bind("<Configure>", self.schedule, add="+")
        notebook.bind("<<NotebookTabChanged>>", self.schedule, add="+")
        notebook.bind("<Destroy>", self.close, add="+")

    def close(self, event):
        if event.widget is not self.notebook: return
        self.closed = True
        if self.pending is not None:
            self.notebook.after_cancel(self.pending)
            self.pending = None

    def schedule(self, event=None):
        if not self.closed and self.pending is None:
            self.pending = self.notebook.after_idle(self.layout)

    def create(self, view, placeholder):
        panel = ttk.Frame(self.notebook)
        canvas = tk.Canvas(panel, width=1, height=1, highlightthickness=0)
        previous = ttk.Button(panel, text="<", width=2,
                              command=lambda: canvas.xview_scroll(-1, "pages"))
        following = ttk.Button(panel, text=">", width=2,
                               command=lambda: canvas.xview_scroll(1, "pages"))
        controls = ttk.Frame(canvas)
        canvas.create_window(0, 0, window=controls, anchor="nw")
        controls.toolbarCanvas = canvas
        controls.toolbarPrevious = previous
        controls.toolbarNext = following
        canvas.pack(side="left", fill="both", expand=True)
        manager = placeholder.winfo_manager()
        options = placeholder.pack_info() if manager == "pack" else None
        if options is not None:
            options.pop("in", None)
            siblings = placeholder.master.pack_slaves()
            index = siblings.index(placeholder)
            if index + 1 < len(siblings): options["before"] = siblings[index + 1]
            placeholder.pack_forget()
        else:
            placeholder.grid_remove()
        placeholder.configure(height=24)
        if manager == "pack": placeholder.pack_propagate(False)
        else: placeholder.grid_propagate(False)
        self.panels[str(view)] = (panel, controls, placeholder, manager, options)

        def resize(event=None):
            width = max(panel.winfo_width(), 1)
            overflow = controls.winfo_reqwidth() > width
            if overflow and not previous.winfo_manager():
                previous.pack(side="left", before=canvas)
                following.pack(side="right")
            elif not overflow and previous.winfo_manager():
                previous.pack_forget()
                following.pack_forget()
                canvas.xview_moveto(0)
            canvas.configure(scrollregion=(0, 0, max(controls.winfo_reqwidth(), canvas.winfo_width()),
                                           max(controls.winfo_reqheight(), 1)))

        bindToolbarFocus(controls, canvas, panel)

        def destroy(event):
            if event.widget is not view: return
            self.panels.pop(str(view), None)
            panel.destroy()
            self.schedule()

        view.bind("<Destroy>", destroy, add="+")
        panel.bind("<Configure>", resize, add="+")
        controls.bind("<Configure>", resize, add="+")
        placeholder.bind("<Configure>", self.schedule, add="+")
        self.schedule()
        return controls

    def layout(self):
        self.pending = None
        notebook = self.notebook
        selected = notebook.select()
        entry = self.panels.get(selected)
        for key, (panel, controls, placeholder, manager, options) in self.panels.items():
            if key == selected: continue
            panel.place_forget()
            if manager == "pack": placeholder.pack_forget()
            else: placeholder.grid_remove()
        if entry is None: return
        panel, controls, placeholder, manager, options = entry
        view = notebook.nametowidget(selected)
        height = max(1, view.winfo_rooty() - notebook.winfo_rooty())
        width = notebook.winfo_width()
        y = max(0, height // 2)
        left, right = 0, width
        # Tk's notebook bbox does not report tab bounds on all themes.
        while left < right:
            middle = (left + right) // 2
            try:
                notebook.index(f"@{middle},{y}")
                left = middle + 1
            except tk.TclError:
                right = middle
        start = left + 4
        if width - start >= 100:
            if manager == "pack": placeholder.pack_forget()
            else: placeholder.grid_remove()
            panel.place(in_=notebook, x=start, y=0, width=width - start, height=height,
                        relwidth=0, relheight=0)
        else:
            if manager == "pack":
                if not placeholder.winfo_manager(): placeholder.pack(**options)
            else:
                placeholder.grid()
            panel.place(in_=placeholder, x=0, y=0, width=0, height=0, relwidth=1, relheight=1)
        panel.lift()
