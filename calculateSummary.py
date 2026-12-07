from cardRefund import isCardRefund


def calculateSummary(movements, refundsOffsetExpenses=False):
    income = expenses = savings = adjustment = 0
    for _, _, movementType, description, cents, account in movements:
        if movementType == "Ingreso" and refundsOffsetExpenses and isCardRefund(
                description, movementType, account):
            expenses -= cents
        elif movementType == "Ingreso": income += cents
        elif movementType == "Gasto": expenses += cents
        elif movementType == "Ahorro": savings += cents
        elif movementType == "Retirada de ahorro": savings -= cents
        elif movementType == "Ajuste de saldo": adjustment += cents
    return income, expenses, savings, income - expenses - savings + adjustment
