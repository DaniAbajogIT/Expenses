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



def bindStacked(view, stacked=None, default=False):
    view.stacked = stacked if stacked is not None else tk.BooleanVar(master=view, value=default)
    trace = view.stacked.trace_add("write", lambda *_: view.draw())
    view.bind(
        "<Destroy>",
        lambda event: view.stacked.trace_remove("write", trace)
        if event.widget is view else None, add="+")


def formatChartAmount(cents):
    sign = "-" if cents < 0 else ""
    return f"{sign}{(abs(cents) + 50) // 100} €"


def chartAmounts(spent, budget):
    return f"{formatChartAmount(spent)} / {formatChartAmount(budget)}"


def getBarLayout(widths, available, minimum, forceCompact):
    if not widths: return False, []
    compact = forceCompact or sum(widths) > available
    if not compact: return False, widths
    width = (
        minimum
        if forceCompact
        else max(minimum, available / len(widths)))
    return True, [width] * len(widths)


def shortenChartLabel(text, labelFont, limit):
    if labelFont.measure(text) <= limit: return text
    while text and labelFont.measure(text + "…") > limit:
        text = text[:-1]
    return text + "…"
