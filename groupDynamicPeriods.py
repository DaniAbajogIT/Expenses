from datetime import date

from monthlyPeriod import movementMonthKey, monthKeyRange
from showExpenseCategories import expenseCategoryTotals
from showMonthlySummary import monthlyTotals


def groupDynamicPeriods(movements, categoryMovements, categories, merges,
                        refundsOffsetExpenses, selectedMonths, periodStart,
                        unit, count, monthStartDay=1):
    if len(movements) != len(categoryMovements):
        raise ValueError("Movement and category data do not match.")
    if unit not in ("Months", "Days") or count < 1:
        raise ValueError("Invalid grouping interval.")
    if not movements: return [], [], {}
    dates = [date.fromisoformat(movement[1]) for movement in movements]
    anchor = date.fromisoformat(periodStart) if periodStart else min(dates)
    buckets = {}
    for movement, categoryMovement, current in zip(movements, categoryMovements, dates):
        currentMonth = movementMonthKey(current, monthStartDay)
        if selectedMonths and currentMonth not in selectedMonths: continue
        if unit == "Days":
            first = anchor.toordinal() + ((current.toordinal() - anchor.toordinal()) // count) * count
            start = date.fromordinal(max(1, first))
            end = date.fromordinal(min(date.max.toordinal(), first + count - 1))
            label = start.isoformat() if count == 1 else f"{start.isoformat()} - {end.isoformat()}"
        else:
            year, month = map(int, currentMonth.split("-"))
            monthIndex = (year - 1) * 12 + month - 1
            first = monthIndex // count * count
            firstYear, firstMonth = divmod(first, 12)
            start = date.fromisoformat(monthKeyRange(
                f"{firstYear + 1:04d}-{firstMonth + 1:02d}",
                monthStartDay)[0])
            last = min(9999 * 12 - 1, first + count - 1)
            lastYear, lastMonth = divmod(last, 12)
            end = date.fromisoformat(monthKeyRange(
                f"{lastYear + 1:04d}-{lastMonth + 1:02d}",
                monthStartDay)[1])
            label = (
                currentMonth if count == 1
                else f"{start.isoformat()[:7]} - "
                     f"{end.isoformat()[:7]}")
        bucket = buckets.setdefault(label, (start.isoformat(), end.isoformat(), [], []))
        bucket[2].append(movement)
        bucket[3].append(categoryMovement)
    rows, categoryRows, ranges = [], [], {}
    for label, (start, end, grouped, groupedCategories) in sorted(buckets.items()):
        monthly = monthlyTotals(
            grouped, refundsOffsetExpenses, monthStartDay)
        if not monthly: continue
        rows.append((label, sum(row[1] for row in monthly), sum(row[2] for row in monthly)))
        categoryTotals, _ = expenseCategoryTotals(
            groupedCategories, categories, merges,
            refundsOffsetExpenses, monthStartDay)
        values = {}
        for _, totals in categoryTotals:
            for category, amount in totals.items():
                values[category] = values.get(category, 0) + amount
        categoryRows.append((label, values))
        ranges[label] = (start, end, frozenset(selectedMonths))
    return rows, categoryRows, ranges
