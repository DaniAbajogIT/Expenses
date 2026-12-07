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



def drawBudgetPie(canvas, x, y, width, title, rows, percentage, height, maxDiameter=130):
    canvas.create_text(
        x, y, text=title, anchor="nw",
        font=("TkDefaultFont", 10, "bold"), tags=("budgetPie",))
    rows = [(name, amount) for name, amount in rows if amount > 0]
    if percentage is not None: rows = groupCatalogRows(rows, percentage)
    total = sum(amount for _, amount in rows)
    if not total:
        canvas.create_text(
            x, y + 26, text="No budget to show.", anchor="nw", tags=("budgetPie",))
        return
    top = y + 26
    available = max(0, height - top - 4)
    diameter = min(maxDiameter, width * 0.48, available)
    start = 90
    legendRows = max(1, int(available // 20))
    labels = []
    for index, (name, amount) in enumerate(rows):
        color = categoryColor(index)
        extent = -360 * amount / total
        bounds = (x, top, x + diameter, top + diameter)
        if amount == total:
            canvas.create_oval(
                *bounds, fill=color, outline="white",
                tags=("budgetPie", "budgetPieSlice"))
        else:
            canvas.create_arc(
                *bounds, start=start, extent=extent, fill=color, outline="white",
                tags=("budgetPie", "budgetPieSlice"))
        start += extent
        label = canvas.create_text(
            0, 0, text=f"{name}: {amount * 100 / total:.1f}%", anchor="nw",
            font=("TkDefaultFont", 8), tags=("budgetPie", "budgetPieLegend"))
        labels.append((label, color))
    legendX = x + diameter + 10
    for column in range(0, len(labels), legendRows):
        columnLabels = labels[column:column + legendRows]
        columnWidth = max(canvas.bbox(label)[2] - canvas.bbox(label)[0]
                          for label, _ in columnLabels) + 26
        for index, (label, color) in enumerate(columnLabels):
            legendY = top + index * 20
            canvas.create_rectangle(
                legendX, legendY + 2, legendX + 9, legendY + 11,
                fill=color, outline="", tags=("budgetPie",))
            canvas.coords(label, legendX + 14, legendY)
        legendX += columnWidth
