import tkinter as tk
from tkinter import ttk


def bindChartTooltip(canvas, tag, text):
    def show(event):
        tooltip = getattr(canvas, "chartTooltip", None)
        if tooltip is None:
            tooltip = canvas.chartTooltip = tk.Toplevel(canvas)
            tooltip.overrideredirect(True)
            label = canvas.chartTooltipLabel = ttk.Label(
                tooltip, padding=4, relief="solid")
            label.pack()
        canvas.chartTooltipLabel.configure(text=text)
        tooltip.update_idletasks()
        root = canvas.winfo_toplevel()
        width, height = (
            root.winfo_screenwidth(), root.winfo_screenheight())
        left, top = (
            root.winfo_rootx() // width * width,
            root.winfo_rooty() // height * height)
        tooltip.geometry(
            f"+{max(left, min(event.x_root + 12, left + width - tooltip.winfo_reqwidth()))}"
            f"+{max(top, min(event.y_root + 12, top + height - tooltip.winfo_reqheight()))}")
        tooltip.deiconify()
        tooltip.lift()
    def hide(event):
        tooltip = getattr(canvas, "chartTooltip", None)
        if tooltip is not None: tooltip.withdraw()
    canvas.tag_bind(tag, "<Enter>", show, add="+")
    canvas.tag_bind(tag, "<Leave>", hide, add="+")
    return tag
