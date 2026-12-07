import tkinter as tk
from decimal import Decimal
from tkinter import font, ttk
from bindChartActions import bindChartActions, cancelChartActions
from createChartControls import createChartControls, readChartPercentage
from formatAmount import formatAmount
from formatProgress import formatProgress
from groupCatalogRows import groupCatalogRows, groupedLabel, splitSmallRows
from manageProjects import projectRows
from showExpenseCategories import categoryColor
from projectTickets.loadProjectCharts import (
    loadProjectChartOverview, loadProjectChartRows,
    loadProjectDetailChart)
from chartTooltip import bindChartTooltip
from formatProjectChartLayout import shortenChartLabel


def drawCompactName(view, center, bottom, name, suffix, tag, height, itemTag=None):
    labelFont = font.Font(root=view.canvas, font="TkDefaultFont")
    text = f"{name} · {suffix}" if suffix else name
    limit = max(0, min(height * 0.3, height - bottom - 10))
    if suffix and labelFont.measure(text) > limit:
        ending = f" · {suffix}"
        shown = (shortenChartLabel(name, labelFont, limit - labelFont.measure(ending)) + ending
                 if labelFont.measure(ending + "…") <= limit else
                 shortenChartLabel(suffix, labelFont, limit))
    else:
        shown = shortenChartLabel(text, labelFont, limit)
    item = view.canvas.create_text(
        center, bottom + 4, text=shown, anchor="e", angle=90,
        font="TkDefaultFont",
        tags=(tag, "compactName", itemTag) if itemTag else (tag, "compactName"))
    if shown != text:
        def showTooltip(event):
            if view.labelTooltip is None:
                view.labelTooltip = tk.Toplevel(view)
                view.labelTooltip.overrideredirect(True)
                view.labelTooltipLabel = ttk.Label(view.labelTooltip, padding=4, relief="solid")
                view.labelTooltipLabel.pack()
            view.labelTooltipLabel.configure(text=text)
            view.labelTooltip.geometry(f"+{event.x_root + 12}+{event.y_root + 12}")
            view.labelTooltip.deiconify()
        view.canvas.tag_bind(item, "<Enter>", showTooltip)
        view.canvas.tag_bind(item, "<Leave>", lambda event: view.labelTooltip.withdraw())
