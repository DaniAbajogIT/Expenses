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



def drawStacked(canvas, center, top, bottom, barWidth, maximum,
                budget, spent, progress, colors, tag, itemTag=None):
    tags = (tag, itemTag) if itemTag else (tag,)
    scale = (bottom - top) / maximum
    left = center - barWidth / 2
    budgetTop = bottom - budget * scale
    if spent > 0:
        canvas.create_rectangle(
            left, bottom - spent * scale, left + barWidth, bottom,
            fill=colors["Spent"], outline="", tags=(*tags, "stackedSpent"))
    canvas.create_rectangle(
        left, budgetTop, left + barWidth, bottom,
        outline=colors["Budget"], width=2, tags=(*tags, "stackedBudget"))
    if progress is not None:
        progressY = bottom - budget * scale * max(0, min(progress, 100)) / 100
        canvas.create_line(
            left, progressY, left + barWidth, progressY,
            fill=colors["Progress"], width=2, tags=(*tags, "stackedProgress"))


def createBarHitArea(canvas, center, top, bottom, barWidth, maximum, budget, spent, stacked, onClick, onDouble=None):
    left = center - barWidth / 2 if stacked else center - barWidth - 4
    right = center + barWidth / 2 if stacked else center + 2 * barWidth + 4
    barTop = bottom - (bottom - top) * max(budget, spent) / maximum
    item = canvas.create_rectangle(
        left, min(barTop, bottom - 6), right, bottom,
        fill="white", outline="", tags=("barHitArea",))
    bindChartActions(canvas, item, onClick, onDouble)
