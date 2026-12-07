import tkinter as tk
from decimal import Decimal, InvalidOperation
from tkinter import messagebox, ttk


def readChartPercentage(view, text, previous):
    try:
        value = Decimal(text.get().strip().replace(",", "."))
        if not value.is_finite() or value < 0 or value > 100:
            raise ValueError("Enter a percentage between 0 and 100.")
    except (InvalidOperation, ValueError):
        text.set(str(previous))
        messagebox.showerror("Invalid percentage", "Enter a percentage between 0 and 100.", parent=view)
        return None
    return value


def bindToolbarFocus(controls, canvas, owner):
    def revealFocus(event):
        widget = event.widget
        current = widget
        while current is not None and current is not controls:
            current = current.master
        if current is None or not canvas.winfo_ismapped(): return
        width = canvas.winfo_width()
        contentWidth = max(controls.winfo_reqwidth(), width)
        left = canvas.canvasx(0) + widget.winfo_rootx() - canvas.winfo_rootx()
        right = left + widget.winfo_width()
        visibleLeft = canvas.canvasx(0)
        if left < visibleLeft or widget.winfo_width() > width:
            canvas.xview_moveto(left / contentWidth)
        elif right > visibleLeft + width:
            canvas.xview_moveto((right - width) / contentWidth)

    top = owner.winfo_toplevel()
    focusBinding = top.bind("<FocusIn>", revealFocus, add="+")

    def removeFocusBinding(event):
        if event.widget is owner: top.unbind("<FocusIn>", focusBinding)

    owner.bind("<Destroy>", removeFocusBinding, add="+")


def createTabToolbar(view, **packOptions):
    frame = ttk.Frame(view)
    frame.pack(fill="x", **packOptions)
    canvas = tk.Canvas(frame, height=1, highlightthickness=0)
    scrollbar = ttk.Scrollbar(frame, orient="horizontal", command=canvas.xview)
    canvas.configure(xscrollcommand=scrollbar.set)
    canvas.pack(fill="x")
    controls = ttk.Frame(canvas)
    canvas.create_window(0, 0, window=controls, anchor="nw")
    controls.toolbarCanvas = canvas
    controls.toolbarScrollbar = scrollbar

    def updateLayout(event=None):
        width = max(canvas.winfo_width(), 1)
        height = max(controls.winfo_reqheight(), 1)
        contentWidth = max(controls.winfo_reqwidth(), width)
        canvas.configure(height=height, scrollregion=(0, 0, contentWidth, height))
        if contentWidth > width:
            if not scrollbar.winfo_manager(): scrollbar.pack(fill="x")
        elif scrollbar.winfo_manager():
            canvas.xview_moveto(0)
            scrollbar.pack_forget()

    bindToolbarFocus(controls, canvas, frame)
    controls.bind("<Configure>", updateLayout, add="+")
    canvas.bind("<Configure>", updateLayout, add="+")
    return controls


def createChartControls(view, parent, stacked=None, stackedCommand=None,
                        stackedValues=None, groupSmall=None, groupCommand=None,
                        percentageText=None, onPercentage=None, fixedOrder=None,
                        onFixedOrder=None, showFinished=None, onShowFinished=None,
                        header=None):
    controls = header.create(view, parent) if header is not None else createTabToolbar(parent)
    if showFinished is not None:
        view.finishedOption = ttk.Checkbutton(
            controls, text="Show finished", variable=showFinished, command=onShowFinished)
        view.finishedOption.pack(side="left", padx=(4, 0))
    if stacked is not None:
        values = {} if stackedValues is None else {
            "onvalue": stackedValues[0], "offvalue": stackedValues[1]}
        view.stackedControl = ttk.Checkbutton(
            controls, text="Stacked", variable=stacked, command=stackedCommand, **values)
        view.stackedControl.pack(side="left", padx=(4, 0))
    if fixedOrder is not None:
        view.fixedOrderOption = ttk.Checkbutton(
            controls, text="Fixed order", variable=fixedOrder, command=onFixedOrder)
        view.fixedOrderOption.pack(side="left", padx=(4, 0))
    if groupSmall is not None:
        view.groupSmallOption = ttk.Checkbutton(
            controls, text="Group small <", variable=groupSmall, command=groupCommand)
        view.groupSmallOption.pack(side="left", padx=(4, 0))
        view.percentageEntry = ttk.Entry(controls, textvariable=percentageText, width=4)
        view.percentageEntry.pack(side="left")
        ttk.Label(controls, text="%").pack(side="left")
        view.percentageEntry.bind("<Return>", onPercentage)
        view.percentageEntry.bind("<FocusOut>", onPercentage)
    return controls
