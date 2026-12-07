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


def monthlyTotals(
        movements, refundsOffsetExpenses=False, startDay=1):
    totals = {}
    for identifier, movementDate, movementType, description, cents, account in movements:
        if movementType not in ("Ingreso", "Gasto"): continue
        try:
            month = movementMonthKey(movementDate, startDay)
        except ValueError as error:
            raise ValueError(f"Movement #{identifier} has an invalid date: {movementDate}") from error
        if cents < 0: raise ValueError(f"Movement #{identifier} has a negative amount.")
        values = totals.setdefault(month, [0, 0])
        if movementType == "Ingreso" and refundsOffsetExpenses and isCardRefund(
                description, movementType, account):
            values[1] -= cents
        else:
            values[0 if movementType == "Ingreso" else 1] += cents
    return [(month, totals[month][0], max(0, totals[month][1]))
            for month in sorted(totals)]


SUMMARY_COLORS = {"income": "#399a64", "expenses": "#d45d5d", "profit": "#4875c1"}


from renderMonthlyChartActions1 import MonthlyChartActions1Mixin
from renderMonthlyChartActions2 import MonthlyChartActions2Mixin

class MonthlyChart(MonthlyChartActions1Mixin, MonthlyChartActions2Mixin, ttk.Frame):
    legendKinds = ("income", "expenses", "profit")


from renderMonthlyTableActions1 import MonthlyTotalsTableActions1Mixin
from renderMonthlyTableActions2 import MonthlyTotalsTableActions2Mixin
from renderMonthlyTableActions3 import MonthlyTotalsTableActions3Mixin

class MonthlyTotalsTable(MonthlyTotalsTableActions1Mixin, MonthlyTotalsTableActions2Mixin, MonthlyTotalsTableActions3Mixin, ttk.Frame):
    pass
