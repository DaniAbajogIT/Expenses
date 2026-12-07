from showExpenseCategories import stableCategoryColor


def loadCategoryState(connection, dateDescending=False):
    rows = list(connection.execute(
        "SELECT name, color, categoryType FROM concepts"))
    missing = [
        (stableCategoryColor(name), name)
        for name, color, categoryType in rows if not color]
    if missing:
        with connection:
            connection.executemany(
                "UPDATE concepts SET color = ? WHERE name = ?",
                missing)
        generated = {name: color for color, name in missing}
        rows = [
            (name, color or generated[name], categoryType)
            for name, color, categoryType in rows]
    rows.sort(key=lambda row: (row[0].casefold(), row[0]))
    colors = {name: color for name, color, _ in rows}
    types = {
        name: categoryType
        if categoryType in ("Fix", "Variable", "Saved")
        else "Variable"
        for name, _, categoryType in rows}
    names = list(colors)
    storedMerges = dict(connection.execute(
        "SELECT member, target FROM category_merges"))
    merges = {}
    for name in names:
        target = storedMerges.get(name)
        seen = {name}
        while target in storedMerges and target not in seen:
            seen.add(target)
            target = storedMerges[target]
        if target and target in colors and target != name:
            merges[name] = target
    periods = list(connection.execute(
        "SELECT id, startDate, endDate, name "
        "FROM category_budget_periods"))
    periods.sort(
        key=lambda period: (period[1] or "", period[0]),
        reverse=dateDescending)
    budgets = {
        (category, period): cents
        for category, period, cents in connection.execute(
            "SELECT category, budgetPeriodId, cents "
            "FROM category_budgets")}
    return names, colors, types, merges, periods, budgets
