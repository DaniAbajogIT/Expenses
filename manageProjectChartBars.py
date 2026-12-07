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

COLORS = {"Budget": "#7aa6d8", "Spent": "#d96868", "Progress": "#74b779"}



def groupProjectBars(rows, percentage=3):
    if percentage is None: return list(rows)
    retained, small = splitSmallRows(rows, percentage)
    if not small: return retained
    budget = sum(row[1] for row in small)
    spent = sum(row[2] for row in small)
    progress = (sum(row[1] * row[3] for row in small) / budget if budget else
                sum(row[3] for row in small) / len(small))
    retained.append((groupedLabel(rows), budget, spent, progress, None))
    return retained


def drawOverview(canvas, x, y, width, title, metrics, spacing=37):
    budget, spent, allocated, progress = metrics
    values = (
        ("Budget", allocated, allocated * 100 / budget if budget else 0),
        ("Spent", spent, spent * 100 / budget if budget else 0),
        ("Progress", progress, progress))
    canvas.create_text(
        x, y, text=title, anchor="nw", font=("TkDefaultFont", 10, "bold"))
    barLeft = x + 74
    barWidth = max(60, width - 148)
    for index, (name, amount, percentage) in enumerate(values):
        middle = y + 30 + index * spacing
        canvas.create_text(x, middle, text=name, anchor="w", fill="#444444")
        canvas.create_rectangle(
            barLeft, middle - 6, barLeft + barWidth, middle + 6,
            fill="#edf0f2", outline="", tags=("overviewBar",))
        if percentage > 0:
            fillWidth = barWidth * min(percentage, 100) / 100
            canvas.create_rectangle(
                barLeft, middle - 6, barLeft + fillWidth, middle + 6,
                fill=COLORS[name], outline="")
        label = (
            formatProgress(percentage) if name == "Progress"
            else f"{formatAmount(amount)} · {percentage:.1f}%")
        canvas.create_text(
            barLeft + barWidth + 6, middle, text=label, anchor="w",
            fill="#b42318" if percentage > 100 and name != "Progress" else "#000000",
            font=("TkDefaultFont", 8))
    return y + 30 + (len(values) - 1) * spacing + 6


def drawGroupedBars(
        canvas, center, top, bottom, barWidth, maximum,
        values, colors, tag, progress=None, compact=False, labelTop=28, itemTag=None):
    for offset, (kind, value) in enumerate(values):
        barHeight = (bottom - top) * value / maximum
        x = center + (offset - 1) * (barWidth + 4)
        if len(values) == 2:
            x = center + (offset - 0.5) * (barWidth + 4) - barWidth / 2
        canvas.create_rectangle(
            x, bottom - barHeight, x + barWidth, bottom,
            fill=colors[kind], outline="",
            tags=(tag, f"{tag}{kind}", itemTag) if itemTag else (tag, f"{tag}{kind}"))
        canvas.create_text(
            x + barWidth / 2, labelTop if compact else bottom - barHeight - 3,
            text=formatProgress(progress) if kind == "Progress" and progress is not None
            else f"{value // 100}", anchor="e" if compact else "s", angle=90 if compact else 0,
            font="TkDefaultFont", tags=(tag, itemTag) if itemTag else (tag,))
