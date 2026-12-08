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
from calculateExpenseSupercategories import (
    SUPERCATEGORIES, SUPER_RATES, supercategoryLabel,
    supercategoryRows)


def expenseCategoryTotals(movements, categories, categoryMerges=None,
                          refundsOffsetExpenses=False, startDay=1):
    totals = {}
    categoryMerges = categoryMerges or {}
    for identifier, movementDate, movementType, description, cents, account in movements:
        isRefund = refundsOffsetExpenses and isCardRefund(description, movementType, account)
        if movementType != "Gasto" and not isRefund: continue
        try:
            month = movementMonthKey(movementDate, startDay)
        except ValueError as error:
            raise ValueError(f"Movement #{identifier} has an invalid date: {movementDate}") from error
        if cents < 0: raise ValueError(f"Movement #{identifier} has a negative amount.")
        category = categories.get(description) or None
        category = categoryMerges.get(category, category)
        monthTotals = totals.setdefault(month, {})
        monthTotals[category] = monthTotals.get(category, 0) + (-cents if isRefund else cents)
    for values in totals.values():
        for category in values: values[category] = max(0, values[category])
    names = {category for values in totals.values() for category in values}
    ordered = sorted((name for name in names if name is not None), key=lambda name: (name.casefold(), name))
    if None in names: ordered.append(None)
    return [(month, totals[month]) for month in sorted(totals)], ordered


def categorySpendingMonths(
        selectedMonths, availableMonths, limit=3,
        dateDescending=True):
    available = sorted(set(availableMonths), reverse=dateDescending)
    selected = sorted(
        set(selectedMonths).intersection(available),
        reverse=dateDescending)
    return selected or available[:limit]


def categoryLabel(category, categories):
    if category is not None: return category
    label = "Uncategorized"
    while label in categories: label += " (unassigned)"
    return label


def categoryColor(index):
    red, green, blue = colorsys.hsv_to_rgb((index * 0.61803398875) % 1, 0.55, 0.8)
    return f"#{int(red * 255):02x}{int(green * 255):02x}{int(blue * 255):02x}"


def stableCategoryColor(category):
    digest = hashlib.sha256(category.encode("utf-8")).digest()
    red, green, blue = colorsys.hsv_to_rgb(int.from_bytes(digest[:4], "big") / 2**32, 0.55, 0.8)
    return f"#{int(red * 255):02x}{int(green * 255):02x}{int(blue * 255):02x}"


def comfortableAxisMaximum(values):
    positive = sorted(value for value in values if value > 0)
    maximum = positive[-1] if positive else 0
    if len(positive) < 3: return maximum
    multipleOutliers = (
        len(positive) >= 4
        and positive[-2] >= positive[-3] * 2
        and maximum >= positive[-3] * 2)
    singleOutlier = (
        len(positive) >= 3
        and maximum >= positive[-2] * 3)
    if multipleOutliers or singleOutlier:
        baseline = positive[-3] if multipleOutliers else positive[-2]
        target = baseline * 115 // 100
        magnitude = 10 ** (len(str(target)) - 1)
        rounded = min(
            (multiple * magnitude for multiple in (1, 2, 5, 10)
             if multiple * magnitude >= target),
            default=target)
        return min(maximum, max(rounded, baseline))
    return maximum


def findSmallCategoryMembers(rows, categories, percentage=10):
    members = {}
    for month, values in rows:
        total = sum(values.values())
        members[month] = {
            category for category in categories
            if values.get(category, 0) > 0 and total
            and values[category] * 100 < total * percentage}
    return members


def groupSmallCategories(rows, categories, percentage: int | Decimal = 10, includeMembers=False, budgetLimits=None):
    other = "Other (small)"
    while other in categories: other += " (grouped)"
    groupedRows = []
    groupedMembers = findSmallCategoryMembers(rows, categories, percentage)
    if budgetLimits is not None:
        for month, values in rows:
            totalBudget = sum(budgetLimits.get((month, category), 0) for category in categories)
            for category in categories:
                budget = budgetLimits.get((month, category), 0)
                smallBudget = budget > 0 and totalBudget and budget * 100 < totalBudget * Fraction(percentage)
                if budget > 0 and not smallBudget:
                    groupedMembers[month].discard(category)
                elif not values.get(category, 0) and smallBudget:
                    groupedMembers[month].add(category)
    retained = set()
    hasGroups = False
    for month, values in rows:
        small = groupedMembers[month]
        if not small:
            groupedRows.append((month, dict(values)))
            retained.update(category for category in categories
                            if values.get(category, 0) or budgetLimits and budgetLimits.get((month, category), 0) > 0)
            continue
        hasGroups = True
        retained.update(category for category in categories
                        if category not in small and (values.get(category, 0)
                           or budgetLimits and budgetLimits.get((month, category), 0) > 0))
        groupedRows.append((
            month,
            {
                **{
                    category: values.get(category, 0)
                    for category in categories if category not in small},
                other: sum(values.get(category, 0)
                           for category in small),
            }))
    names = [category for category in categories
             if category in retained or not hasGroups]
    if hasGroups: names.append(other)
    result = (groupedRows, names)
    return (*result, groupedMembers, other) if includeMembers else result


def drawMonthCheck(canvas, x, y, month, selectedMonths):
    tags = ("month-check", f"month:{month}")
    canvas.create_rectangle(x - 12, y - 5, x + 12, y + 19, fill="", outline="", tags=(*tags, "month-hit"))
    canvas.create_rectangle(x - 6, y, x + 6, y + 12, fill="white", outline="#555555", tags=tags)
    canvas.create_line(x - 4, y + 6, x - 1, y + 9, x + 5, y + 2, fill="#0066cc", width=2,
                       state="normal" if month in selectedMonths else "hidden",
                       tags=(*tags, "month-checkmark"))


def updateMonthChecks(canvas, selectedMonths):
    for item in canvas.find_withtag("month-checkmark"):
        month = next(tag[6:] for tag in canvas.gettags(item) if tag.startswith("month:"))
        canvas.itemconfigure(item, state="normal" if month in selectedMonths else "hidden")


def selectChartMonth(canvas, event, onSelect, onToggle=None):
    x, y = canvas.canvasx(event.x), canvas.canvasy(event.y)
    for item in reversed(canvas.find_overlapping(x, y, x, y)):
        tags = canvas.gettags(item)
        month = next((tag[6:] for tag in tags if tag.startswith("month:")), None)
        if month and "month-check" in tags and onToggle is not None:
            onToggle(month)
            return "break"
        if month and onSelect is not None:
            onSelect(month)
            return "break"


from renderExpenseCategoryActions1 import ExpenseCategoryChartActions1Mixin
from renderExpenseCategoryActions2 import ExpenseCategoryChartActions2Mixin
from renderExpenseCategoryActions3 import ExpenseCategoryChartActions3Mixin
from renderExpenseCategoryActions4 import ExpenseCategoryChartActions4Mixin
from renderExpenseCategoryActions5 import ExpenseCategoryChartActions5Mixin
from renderExpenseCategoryActions6 import ExpenseCategoryChartActions6Mixin
from renderExpenseCategoryActions7 import ExpenseCategoryChartActions7Mixin

class ExpenseCategoryChart(ExpenseCategoryChartActions1Mixin, ExpenseCategoryChartActions2Mixin, ExpenseCategoryChartActions3Mixin, ExpenseCategoryChartActions4Mixin, ExpenseCategoryChartActions5Mixin, ExpenseCategoryChartActions6Mixin, ExpenseCategoryChartActions7Mixin, ttk.Frame):
    pass


