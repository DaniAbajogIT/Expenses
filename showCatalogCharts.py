import tkinter as tk
from decimal import Decimal
from tkinter import font, ttk

from bindChartActions import bindChartActions, cancelChartActions
from createChartControls import createChartControls, readChartPercentage
from formatAmount import formatAmount
from groupCatalogRows import groupCatalogRows, groupedLabel, splitSmallRows
from loadCatalogSpending import loadCatalogSpending
from showExpenseCategories import categoryColor
from showProjectCharts import bindStacked
from chartTooltip import bindChartTooltip

from renderCatalogChart import CatalogChartViewRendercatalogchart

class CatalogChartView(CatalogChartViewRendercatalogchart, ttk.Frame):
    def __init__(self, parent, connection, kind, getItemIds=None, chartHeader=None,
                 onSelect=None, onOpenItems=None):
        super().__init__(parent, padding=6)
        self.connection = connection
        self.kind = kind
        self.getItemIds = getItemIds
        self.onSelect = onSelect
        self.onOpenItems = onOpenItems
        self.productRows = []
        self.supplierRows = []
        self.productEntries = []
        self.supplierEntries = []
        self.summary = tk.StringVar()
        header = ttk.Frame(self)
        header.pack(fill="x")
        bindStacked(self)
        self.groupSmall = tk.BooleanVar(master=self, value=False)
        self.smallPercentage = Decimal(3)
        self.smallPercentageText = tk.StringVar(master=self, value="3")
        chartFrame = ttk.Frame(self)
        chartFrame.pack(fill="both", expand=True, pady=(6, 0))
        self.chartControls = createChartControls(
            self, header, stacked=self.stacked,
            groupSmall=self.groupSmall, groupCommand=self.draw,
            percentageText=self.smallPercentageText, onPercentage=self.applySmallPercentage,
            header=chartHeader)
        ttk.Label(self.chartControls, textvariable=self.summary).pack(side="left", padx=(12, 0))
        self.legendFont = font.nametofont("TkDefaultFont", root=self)
        self.canvas = tk.Canvas(
            chartFrame, background="white", highlightthickness=0)
        horizontal = ttk.Scrollbar(
            chartFrame, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(xscrollcommand=horizontal.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        horizontal.grid(row=1, column=0, sticky="ew")
        chartFrame.rowconfigure(0, weight=1)
        chartFrame.columnconfigure(0, weight=1)
        self.canvas.bind("<Configure>", self.draw)
    def applySmallPercentage(self, event=None):
        percentage = readChartPercentage(self, self.smallPercentageText, self.smallPercentage)
        if percentage is None: return
        if hasattr(self, "saveViewPercentage") and not self.saveViewPercentage(percentage):
            self.smallPercentageText.set(str(self.smallPercentage))
            return
        self.smallPercentage = percentage
        self.smallPercentageText.set(str(percentage))
        self.draw()
    def refresh(self):
        itemIds = self.getItemIds() if self.getItemIds is not None else None
        self.productEntries, self.supplierEntries = loadCatalogSpending(
            self.connection, itemIds, includeItems=True)
        self.productRows = [(name, amount) for name, amount, _, _ in self.productEntries]
        self.supplierRows = [(name, amount) for name, amount, _, _ in self.supplierEntries]
        total = sum(amount for name, amount in self.productRows)
        self.summary.set(f"{self.kind} | Spent: {formatAmount(total)}")
        self.draw()

from bindClassMixins import bindClassMixins
bindClassMixins(CatalogChartView, globals())
