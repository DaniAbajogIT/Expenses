from datetime import date

from monthlyPeriod import monthKeyRange


SUPERCATEGORIES = ("Fix", "Variable", "Saved")
SUPER_RATES = {"Fix": 50, "Variable": 30, "Saved": 20}


def fullMonthIncomeByMonth(rows, monthStartDay=1, today=None):
    today = today or date.today()
    todayText = today.isoformat()
    completed = [
        income for month, income, _ in rows
        if monthKeyRange(month, monthStartDay)[1] < todayText]
    income = (
        round(sum(completed) / len(completed))
        if completed else None)
    return {
        month: (
            income
            if income is not None
            and monthKeyRange(month, monthStartDay)[0]
            <= todayText <= monthKeyRange(month, monthStartDay)[1]
            else amount)
        for month, amount, _ in rows}


def supercategoryLabel(name):
    return (
        f"{name} ({SUPER_RATES[name]:.0f}%)"
        if name in SUPER_RATES else str(name))


def supercategoryRows(
        rows, categoryTypes, categoryMerges, incomeByMonth=None):
    incomeByMonth = incomeByMonth or {}
    result = []
    for month, values in rows:
        grouped = {name: 0 for name in SUPERCATEGORIES}
        for category, amount in values.items():
            target = categoryMerges.get(category, category)
            categoryType = categoryTypes.get(
                target, "Variable")
            if categoryType == "Saved":
                continue
            grouped[categoryType] += amount
        income = incomeByMonth.get(month)
        if income is not None:
            grouped["Saved"] = (
                income - grouped["Fix"] - grouped["Variable"])
        result.append((month, grouped))
    return result
