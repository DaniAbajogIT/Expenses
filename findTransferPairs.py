import re
from datetime import date


TRANSFER_WORDS = re.compile(
    r"\b(?:common|com[uú]n|transfer|transferencia|traspaso|account|cuenta|"
    r"contribution|aportaci[oó]n)\b", re.IGNORECASE)
EXPENSE_TYPES = {"gasto", "expense"}
INCOME_TYPES = {"ingreso", "income"}


def normalizedDescription(value):
    return " ".join(re.sub(r"[^\w]+", " ", value.casefold()).split())


def transferPairs(movements, maximumDays=7):
    expenses = [row for row in movements if row[2].casefold() in EXPENSE_TYPES]
    incomes = [row for row in movements if row[2].casefold() in INCOME_TYPES]
    candidates = []
    for expense in expenses:
        expenseDate = date.fromisoformat(expense[1])
        expenseDescription = normalizedDescription(expense[3])
        for income in incomes:
            if abs(expense[4]) != abs(income[4]): continue
            distance = abs((expenseDate - date.fromisoformat(income[1])).days)
            if distance > maximumDays: continue
            incomeDescription = normalizedDescription(income[3])
            expenseTransfer = bool(TRANSFER_WORDS.search(expense[3]))
            incomeTransfer = bool(TRANSFER_WORDS.search(income[3]))
            if not expenseTransfer or not incomeTransfer: continue
            if expense[5] and income[5] and expense[5] == income[5]: continue
            reason = "Transfer wording on both movements"
            if distance:
                reason += f"; {distance} day gap"
            score = (
                expenseDescription != incomeDescription, distance,
                expense[0], income[0])
            candidates.append((score, expense, income, distance, reason))
    pairs = []
    usedExpenses, usedIncomes = set(), set()
    for _, expense, income, distance, reason in sorted(candidates):
        if expense[0] in usedExpenses or income[0] in usedIncomes: continue
        usedExpenses.add(expense[0])
        usedIncomes.add(income[0])
        pairs.append((expense, income, distance, reason))
    return pairs


def deleteTransferPairs(connection, pairs):
    identifiers = {movement[0] for pair in pairs for movement in pair[:2]}
    with connection:
        connection.executemany(
            "DELETE FROM movements WHERE id = ?", ((value,) for value in identifiers))
    return len(identifiers)
