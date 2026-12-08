from datetime import date

from calculateSummary import calculateSummary
from calculateCategoryBudgets import calculateCategoryBudgets
from calculateExpenseSupercategories import fullMonthIncomeByMonth
from formatAmount import formatAmount
from getAcceptedDuplicates import getAcceptedDuplicates
from groupDynamicPeriods import groupDynamicPeriods
from showExpenseCategories import (
    SUPERCATEGORIES, SUPER_RATES, expenseCategoryTotals,
    updateMonthChecks, supercategoryRows)
from monthlyPeriod import monthKeyRange, movementMonthKey





def renderMovementTableAction(self, accepted=None):
    month = self.selectedMonth
    self.tableFilter.clear(False)
    invalidDates = []
    source = (self.allMovements if self.movementScopeActive and self.movementScopeAllDates else
              self.movements if not self.movementScopeActive
              or self.monthMovementLabel == "All movements"
              else self.reportedMovements)
    if accepted is None: accepted = getAcceptedDuplicates(self.connection)
    detailRows = self.displayedMovementRows(source)
    for item, identifier, movementDate, movementType, description, cents, account, category, _ in detailRows:
        effectiveType = ("Gasto" if movementType == "Refund" else
                         {"Expense": "Gasto", "Income": "Ingreso"}.get(
                             movementType, movementType))
        if self.movementScopeActive and self.monthMovementType and effectiveType != self.monthMovementType: continue
        effectiveCategory = category or None
        if (self.movementScopeActive and self.monthMovementCategories is not None
                and effectiveCategory not in self.monthMovementCategories):
            continue
        if self.movementScopeActive and not self.movementScopeAllDates:
            try:
                movementMonth = movementMonthKey(
                    movementDate, self.monthStartDay)
            except ValueError:
                invalidDates.append(identifier)
                continue
            if month and movementMonth != month: continue
            if self.movementScopeRange is not None:
                start, end = self.movementScopeRange
                if not start <= date.fromisoformat(movementDate).isoformat() <= end: continue
            if self.movementScopeMonths and movementMonth not in self.movementScopeMonths:
                continue
            if (self.monthMovementLabel != "All movements" and month is None
                    and self.movementScopeMonths is None and self.selectedMonths
                    and movementMonth not in self.selectedMonths):
                continue
        displayedDescription = (f"{description} ({self.monthMovementChartLabel})"
                                if self.movementScopeActive and self.monthMovementChartLabel else description)
        self.table.insert("", "end", iid=item, values=(
            movementDate, movementType,
            displayedDescription,
            category or "", account, formatAmount(cents),
            "Yes" if identifier in accepted else "No"))
    self.tableFilter.load()
    scope = ("All dates" if self.movementScopeActive and self.movementScopeAllDates else (
        month or (" - ".join(self.movementScopeRange) if self.movementScopeRange else None)
        or (", ".join(sorted(self.selectedMonths))
                  if self.selectedMonths else "All months")))
    message = (f"{scope} — {self.monthMovementLabel}" if self.movementScopeActive
               else "All movements")
    if invalidDates: message += f" | Invalid date in movement #{invalidDates[0]}"
    self.movementScopeMessage.set(message)
    self.updateMovementTotal()


def updateMovementTotalAction(self):
    total = 0
    negativeOnly = True
    hasValues = False
    for item in self.table.get_children():
        try:
            value = self.tableFilter.signedTableAmount(
                item, "amount")
        except ValueError:
            continue
        hasValues = True
        negativeOnly = negativeOnly and value <= 0
        total += value
    if hasValues and negativeOnly: total = abs(total)
    self.movementTotal.set(
        f" |  Total: {formatAmount(total)}")


def updateSummaryAction(self):
    periodMovements = getattr(self, "movements", [])
    income, expenses, _, _ = calculateSummary(
        periodMovements, self.cardRefundsOffsetExpenses.get())
    profit = income - expenses
    amounts = ("unavailable",) * 3 if getattr(self, "periodInvalidDates", []) else (
        formatAmount(income), formatAmount(expenses), formatAmount(profit))
    metrics = [
        ("income", f"Period | Income: {amounts[0]}"),
        ("expenses", f"Expenses: {amounts[1]}"),
        ("profit", f"Profit: {amounts[2]}"),
        ("current", f"Current: {formatAmount(self.totalAvailable)} (database)"),
    ]
    total = f"Movements: {len(getattr(self, 'allMovements', []))}"
    self.summary.set("  ".join([total] + [value for _, value in metrics]))
    self.summaryLabel.configure(text=total)
    for key, label in self.summaryMetricLabels.items():
        metric = next((value for metricKey, value in metrics if metricKey == key), "")
        color = self.monthlyChart.legendColors.get(key, "#0066cc" if key == "current" else "")
        label.configure(
            text=f" |  {metric}" if metric else "",
            foreground=color)
    self.periodHeader.schedule()

from renderExpenseSummaries import updateExpenseCategoriesAction, updateMonthlyDetailAction
from bindModuleFunctions import bindModuleFunctions
bindModuleFunctions(globals(), ['updateExpenseCategoriesAction', 'updateMonthlyDetailAction'])
