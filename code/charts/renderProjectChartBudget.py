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



def drawBudgetPie(
        canvas, x, y, width, title, rows, percentage, height,
        maxDiameter=130, tag="budgetPie", emptyText="No budget to show.",
        compact=False, showLegend=True):
    canvas.create_text(
        x, y, text=title, anchor="nw",
        font=("TkDefaultFont", 9 if compact else 10, "bold"),
        tags=(tag, "projectPies"))
    rows = [(name, amount) for name, amount in rows if amount > 0]
    if percentage is not None: rows = groupCatalogRows(rows, percentage)
    total = sum(amount for _, amount in rows)
    if not total:
        canvas.create_text(
            x, y + 26, text=emptyText, anchor="nw",
            tags=(tag, "projectPies"))
        return
    top = y + 26
    available = max(0, height - top - 4)
    diameter = min(
        maxDiameter, width * (0.46 if compact else 0.48), available)
    if compact:
        diameter = min(diameter, 58)
        pieLeft = x + max(0, (width - diameter) / 2)
    else:
        pieLeft = x
    start = 90
    legendRows = max(1, int(available // 20))
    labels = []
    for index, (name, amount) in enumerate(rows):
        color = categoryColor(index)
        extent = -360 * amount / total
        bounds = (
            pieLeft, top, pieLeft + diameter, top + diameter)
        if amount == total:
            canvas.create_oval(
                *bounds, fill=color, outline="white",
                tags=(tag, "projectPies", f"{tag}Slice"))
        else:
            canvas.create_arc(
                *bounds, start=start, extent=extent, fill=color, outline="white",
                tags=(tag, "projectPies", f"{tag}Slice"))
        start += extent
        if not showLegend: continue
        label = canvas.create_text(
            0, 0, text=f"{name}: {amount * 100 / total:.1f}%", anchor="nw",
            font=("TkDefaultFont", 8),
            tags=(tag, "projectPies", f"{tag}Legend"))
        labels.append((label, color))
    legendX = pieLeft + diameter + 10
    for column in range(0, len(labels), legendRows):
        columnLabels = labels[column:column + legendRows]
        columnWidth = max(canvas.bbox(label)[2] - canvas.bbox(label)[0]
                          for label, _ in columnLabels) + 26
        for index, (label, color) in enumerate(columnLabels):
            legendY = top + index * 20
            canvas.create_rectangle(
                legendX, legendY + 2, legendX + 9, legendY + 11,
                fill=color, outline="", tags=(tag, "projectPies"))
            canvas.coords(label, legendX + 14, legendY)
        legendX += columnWidth


def drawSharedBudgetPieLegend(
        canvas, x, y, width, height, rows, percentage):
    rows = [(name, amount) for name, amount in rows if amount > 0]
    if percentage is not None:
        rows = groupCatalogRows(rows, percentage)
    total = sum(amount for _, amount in rows)
    if not total: return
    labelFont = font.nametofont(
        "TkDefaultFont", root=canvas)
    spacing = 17
    rowCount = max(1, int(height // spacing))
    columnCount = max(1, (len(rows) + rowCount - 1) // rowCount)
    columnWidth = max(1, width / columnCount)
    for index, (name, amount) in enumerate(rows):
        text = f"{name}: {amount * 100 / total:.1f}%"
        while (text
               and labelFont.measure(text) > columnWidth - 18):
            text = f"{text.removesuffix('…')[:-1]}…"
            if text == "…": break
        row = index % rowCount
        column = index // rowCount
        legendX = x + column * columnWidth
        legendY = y + row * spacing
        color = categoryColor(index)
        canvas.create_rectangle(
            legendX, legendY + 2, legendX + 8, legendY + 10,
            fill=color, outline="", tags=(
                "budgetPie", "projectPies"))
        canvas.create_text(
            legendX + 12, legendY,
            text=text, anchor="nw",
            font=("TkDefaultFont", 8),
            tags=(
                "budgetPie", "projectPies",
                "budgetPieLegend"))
