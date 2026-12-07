from formatAmount import formatAmount


def formatBudgetDetails(spent, budget, partial=False):
    budgetText = formatAmount(round(budget)) if budget is not None else "Not set"
    if partial: budgetText += " (partial)"
    remaining = formatAmount(round(budget - spent)) if budget is not None else "N/A"
    percentage = f"{float(spent / budget * 100):.1f}%" if budget else "N/A"
    return f"Budget: {budgetText}\nSpent: {formatAmount(spent)}\nRemaining: {remaining}\nUsed: {percentage}"
