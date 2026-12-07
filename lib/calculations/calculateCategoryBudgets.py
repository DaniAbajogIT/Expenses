from datetime import date
from fractions import Fraction

from monthlyPeriod import monthKeyRange, monthStartDate, movementMonthKey


def budgetMonthRange(current, startDay):
    firstStart = monthStartDate(1, 1, startDay)
    if current < firstStart:
        return "0000-12", date.min.toordinal(), firstStart.toordinal() - 1
    key = movementMonthKey(current, startDay)
    if key == "9999-12":
        return key, monthStartDate(9999, 12, startDay).toordinal(), date.max.toordinal()
    start, end = monthKeyRange(key, startDay)
    return key, date.fromisoformat(start).toordinal(), date.fromisoformat(end).toordinal()


def selectBudgetPeriod(bounds, start, end):
    points = {start, end + 1}
    for first, last in bounds.values():
        if first <= end and last >= start:
            points.update((max(start, first), min(end, last) + 1))
    days = {}
    ordered = sorted(points)
    for left, right in zip(ordered, ordered[1:]):
        active = [(first, identifier) for identifier, (first, last) in bounds.items()
                  if first <= left <= last]
        if not active: continue
        identifier = max(active)[1]
        days[identifier] = days.get(identifier, 0) + right - left
    if not days: return None
    return max(days, key=lambda identifier: (days[identifier], bounds[identifier][0], identifier))


def calculateCategoryBudgets(ranges, categories, merges, periods, budgets, periodStart="", periodEnd="", monthStartDay=1):
    bounds = {
        identifier: (date.fromisoformat(start).toordinal() if start else 1,
                     date.fromisoformat(end).toordinal() if end else date.max.toordinal())
        for identifier, start, end, _ in periods}
    rules = {}
    for (name, identifier), cents in budgets.items():
        if identifier in bounds:
            rules.setdefault(merges.get(name, name), {}).setdefault(name, {})[identifier] = cents
    result = {}
    winners = {}
    for label, (start, end, selectedMonths) in ranges.items():
        first = max(date.fromisoformat(start).toordinal(),
                    date.fromisoformat(periodStart).toordinal() if periodStart else 1)
        last = min(date.fromisoformat(end).toordinal(),
                   date.fromisoformat(periodEnd).toordinal() if periodEnd else date.max.toordinal())
        segments = []
        current = first
        while current <= last:
            key, monthStart, monthEnd = budgetMonthRange(date.fromordinal(current), monthStartDay)
            endDay = min(last, monthEnd)
            if not selectedMonths or key in selectedMonths:
                if key not in winners: winners[key] = selectBudgetPeriod(bounds, monthStart, monthEnd)
                segments.append((winners[key], endDay - current + 1, monthEnd - monthStart + 1))
            current = endDay + 1
        for category in categories:
            members = rules.get(category)
            if not members or not segments: continue
            total = Fraction(0)
            for identifier, days, monthDays in segments:
                if identifier is None or any(identifier not in amounts for amounts in members.values()): break
                total += Fraction(sum(amounts[identifier] for amounts in members.values()) * days, monthDays)
            else:
                result[(label, category)] = total
    return result
