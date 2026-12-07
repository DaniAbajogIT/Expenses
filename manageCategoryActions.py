import json
import sqlite3
from datetime import date, timedelta
from tkinter import messagebox

from planBudgetPeriods import (
    BudgetPeriod, formatPeriodEnd, formatPeriodStart, parsePeriodEnd,
    parsePeriodStart, planBudgetPeriods, updateAutomaticEnds)
from showConceptRules import normalizeConcept
from suggestBudgetName import suggestBudgetName
from validateDate import validateDate
from bindModuleFunctions import bindModuleFunctions


from manageCategoryBudgetActions import (
    saveBudgetPeriodAction,
    deleteBudgetPeriodAction)

from manageCategoryMutationActions import (
    saveCategoryColorAction,
    setCategoryMergeAction,
    clearCategoryMergeAction,
    renameCategoryAction,
    deleteCategoryAction,
    addConceptNamesAction)

bindModuleFunctions(globals(), (
    "saveBudgetPeriodAction", "deleteBudgetPeriodAction",
    "saveCategoryColorAction", "setCategoryMergeAction",
    "clearCategoryMergeAction", "renameCategoryAction",
    "deleteCategoryAction", "addConceptNamesAction"))

def suggestBudgetStart(periods):
    today = date.today()
    current = today.replace(day=1)
    if not periods: return "From beginning"
    existing = [period for period in periods if not period[1] or period[1] <= current.isoformat()]
    if not existing: return current.isoformat()
    latest = max(existing, key=lambda period: (period[1] or "", period[0]))
    start = date.fromisoformat(latest[1]) if latest[1] else None
    if start == current:
        if start.year == 9999 and start.month == 12: return start.isoformat()
        nextMonth = (start.replace(day=28) + timedelta(days=4)).replace(day=1)
        following = [date.fromisoformat(period[1]) for period in periods if period[1] and period[1] > start.isoformat()]
        if following and min(following) <= nextMonth: return (start + timedelta(days=1)).isoformat()
        return nextMonth.isoformat()
    return current.isoformat()


def suggestBudgetBetween(previous, following, automatic=False):
    if previous is None: return "From beginning"
    current = date.today().replace(day=1)
    if previous[1]:
        start = date.fromisoformat(previous[1])
        if start == date.max: return start.isoformat()
        current = max(current, start + timedelta(days=1))
    if previous[2] and not automatic:
        end = date.fromisoformat(previous[2])
        if end < date.max: current = max(current, end + timedelta(days=1))
    if following and following[1]:
        nextStart = date.fromisoformat(following[1])
        if current >= nextStart and nextStart > date.min:
            candidate = nextStart - timedelta(days=1)
            if not previous[1] or candidate > date.fromisoformat(previous[1]): current = candidate
    return current.isoformat()


def parseBudgetDate(value, reference=None, isEnd=False):
    value = str(value or "").strip()
    if value.casefold() in (
            "", "never", "start", "begin", "end",
            "from beginning", "from the beginning",
            "until the end"):
        return None
    if not value.isdigit() or len(value) > 2:
        return validateDate(value)
    day = int(value)
    if not 1 <= day <= 31:
        raise ValueError("Enter a day from 1 to 31.")
    base = reference or date.today()
    if isEnd and reference is not None:
        year, month = base.year, base.month
    else:
        year, month = base.year, base.month
        if day < base.day: month += 1
        if month == 13:
            year, month = year + 1, 1
    try:
        parsed = date(year, month, day)
    except ValueError:
        raise ValueError("That day does not exist in the selected month.") from None
    if isEnd and reference is not None and parsed < reference:
        month += 1
        if month == 13:
            year, month = year + 1, 1
        parsed = date(year, month, day)
    return parsed.isoformat()
















