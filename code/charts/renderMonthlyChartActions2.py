import tkinter as tk
from datetime import date
from tkinter import font, messagebox, ttk
from cardRefund import isCardRefund
from createChartControls import createTabToolbar
from drawChartLegend import drawChartLegend
from formatAmount import formatAmount
from filterTable import TableFilter, stripeRows
from highlightBudgetCells import BudgetHighlights
from chartTooltip import bindChartTooltip
from monthlyPeriod import movementMonthKey
from showExpenseCategories import (
    SUPERCATEGORIES, SUPER_RATES, categoryLabel, drawMonthCheck,
    selectChartMonth, supercategoryLabel, supercategoryRows)


class MonthlyChartActions2Mixin:
    def setRows(self, rows, error=None):
        self.rows = sorted(rows, key=lambda row: row[0], reverse=self.dateDescending)
        self.error = error
        self.drawChart()

    def drawChart(self, event=None):
        self.chart.delete("all")
        maximum = max((max(income, expenses) for _, income, expenses in self.rows), default=0)
        minimum = min((income - expenses for _, income, expenses in self.rows), default=0)
        minimum = min(0, minimum)
        axisFont = font.nametofont("TkDefaultFont", root=self.chart)
        defaultSize = abs(axisFont.actual("size"))
        self.labelFonts = [axisFont] + [
            font.Font(root=self.chart, family=axisFont.actual("family"), size=size)
            for size in range(defaultSize - 1, 2, -1)]
        left = max(75, axisFont.measure(formatAmount(maximum)) + 12, axisFont.measure(formatAmount(minimum)) + 12)
        monthWidth = max(44, max((axisFont.measure(month) + 4 for month, _, _ in self.rows), default=0))
        width = max(self.chart.winfo_width(), left + len(self.rows) * monthWidth + 10)
        labels = [f"{'-' if value <= -50 else ''}{(abs(value) + 50) // 100}"
                  for _, income, expenses in self.rows for value in (income, expenses, income - expenses)]
        height = max(self.chart.winfo_height(), 1)
        self.chart.configure(scrollregion=(0, 0, width, height))
        self.chart.xview_moveto(0 if self.dateDescending else 1)
        if not self.rows:
            self.chart.create_text(width // 2, height // 2, text=self.error or "No income or expenses.", width=max(width - 20, 1))
            return
        top, bottom = 12, height - 44
        span = maximum - minimum
        zero = bottom - (bottom - top) * -minimum / span if span else bottom
        steps = max(1, min(4, (bottom - top) // 22))
        for step in range(steps + 1):
            y = bottom - (bottom - top) * step / steps
            self.chart.create_line(left, y, width - 10, y, fill="#dddddd")
            if abs(y - zero) >= 14:
                self.chart.create_text(left - 8, y, text=formatAmount(minimum + span * step // steps), anchor="e")
        self.chart.create_line(left, zero, width - 10, zero, fill="#777777", tags=("zero",))
        self.chart.create_text(left - 8, zero, text=formatAmount(0), anchor="e")
        groupWidth = (width - left - 10) / len(self.rows)
        barWidth = min(22, (groupWidth - 8) / 3)
        for index, (month, income, expenses) in enumerate(self.rows):
            x = left + index * groupWidth + (groupWidth - 3 * barWidth - 4) / 2
            bars = ((income, self.legendColors["income"], "income"),
                    (expenses, self.legendColors["expenses"], "expenses"),
                    (income - expenses, self.legendColors["profit"], "profit"))
            for barIndex, ((value, color, tag), label) in enumerate(zip(bars, labels[index * 3:index * 3 + 3])):
                if tag in self.disabledKinds:
                    continue
                barX = x + barIndex * (barWidth + 2)
                end = zero - (bottom - top) * value / span if span else zero
                bar = self.chart.create_rectangle(
                    barX, min(end, zero),
                    barX + barWidth, max(end, zero),
                    fill=color, outline="",
                    tags=(tag, f"month:{month}"))
                bindChartTooltip(
                    self.chart, bar,
                    f"{month}\n{tag.title()}: {formatAmount(value)}")
                labelFont = next((candidate for candidate in self.labelFonts
                                  if candidate.measure(label) <= max(1, bottom - top)),
                                 self.labelFonts[-1])
                labelHalfHeight = labelFont.measure(label) / 2
                y = max(top + labelHalfHeight, min(bottom - labelHalfHeight, (end + zero) / 2))
                self.chart.create_text(barX + barWidth / 2, y, text=label, font=labelFont, angle=90, tags=("value-label", f"{tag}-label", f"month:{month}"))
            monthLabel = self.chart.create_text(
                left + (index + 0.5) * groupWidth,
                bottom + 5, text=month, anchor="n",
                tags=(f"month:{month}", "month-label"))
            bindChartTooltip(
                self.chart, monthLabel,
                f"{month}\nIncome: {formatAmount(income)}"
                f"\nExpenses: {formatAmount(expenses)}"
                f"\nProfit / Saved: {formatAmount(income - expenses)}")
            drawMonthCheck(self.chart, left + (index + 0.5) * groupWidth, bottom + 26, month, self.selectedMonths)

    def setLegendColors(self, colors):
        self.legendColors.update(colors)
        self.drawLegend()
        self.drawChart()

    def setDisabledKinds(self, kinds):
        self.disabledKinds = set(kinds)
        self.drawLegend()
        self.drawChart()
