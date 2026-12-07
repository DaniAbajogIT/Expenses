import colorsys
import hashlib
import math
import tkinter as tk
from datetime import date
from decimal import Decimal
from fractions import Fraction
from tkinter import font, messagebox, simpledialog, ttk
from createChartControls import createChartControls, readChartPercentage
from drawChartLegend import drawChartLegend
from formatAmount import formatAmount
from formatBudgetDetails import formatBudgetDetails
from parseBankAmount import parseBankAmount
from cardRefund import isCardRefund
from configureToolWindow import configureToolWindow
from monthlyPeriod import movementMonthKey
from showExpenseCategories import categoryLabel


class ExpenseCategoryChartActions7Mixin:
    def showLegendCategoryTotal(self, event):
        x, y = self.legend.canvasx(event.x), self.legend.canvasy(event.y)
        category = None
        found = False
        for item in reversed(self.legend.find_overlapping(x, y, x, y)):
            index = next((
                int(tag.split(":", 1)[1])
                for tag in self.legend.gettags(item)
                if tag.startswith("legend-category:")), None)
            if index is None: continue
            categories = self.legendCategories()
            category = categories[index] if index < len(categories) else None
            found = index < len(categories)
            break
        if not found:
            self.hideBarDetails()
            return
        if category in self.displayCategories:
            rows = self.displayRows
        else:
            rows = self.rows
        total = sum(
            values.get(category, 0) for _, values in rows)
        self.showTooltip(
            f"{categoryLabel(category, self.categories)}: "
            f"{formatAmount(total)}", event)

    def showTooltip(self, text, event):
        if self.tooltip is None:
            self.tooltip = tk.Toplevel(self)
            self.tooltip.overrideredirect(True)
            self.tooltipLabel = ttk.Label(
                self.tooltip, padding=4, relief="solid")
            self.tooltipLabel.pack()
        self.tooltipLabel.configure(text=text)
        self.tooltip.update_idletasks()
        root = self.winfo_toplevel()
        screenWidth = root.winfo_screenwidth()
        screenHeight = root.winfo_screenheight()
        screenLeft = (
            root.winfo_rootx() // screenWidth) * screenWidth
        screenRight = screenLeft + screenWidth
        left = min(
            event.x_root + 12,
            screenRight - self.tooltip.winfo_reqwidth())
        top = min(
            event.y_root + 12,
            screenHeight - self.tooltip.winfo_reqheight())
        self.tooltip.geometry(
            f"+{max(screenLeft, left)}+{max(0, top)}")
        self.tooltip.deiconify()
        self.tooltip.lift()

    def hideBarDetails(self, event=None):
        if self.tooltip is not None: self.tooltip.withdraw()
