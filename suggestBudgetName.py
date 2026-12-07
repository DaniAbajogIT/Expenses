def suggestBudgetName(names):
    used = {(name or "").strip().casefold() for name in names}
    index = 1
    while f"name{index}" in used: index += 1
    return f"Name{index}"
