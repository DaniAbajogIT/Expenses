import sqlite3
from pathlib import Path

from calculateSummary import calculateSummary
from getMovements import getMovements
from monthlyPeriod import movementMonthKey, normalizeMonthStartDay
from projectTickets.loadProjectData import projectRows


def loadWebData(databasePath, limit=40):
    path = Path(databasePath).expanduser().resolve()
    if not path.is_file():
        raise ValueError(f"Database not found: {path}")
    connection = sqlite3.connect(
        f"{path.as_uri()}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        movements = getMovements(connection)
        settings = dict(connection.execute(
            "SELECT key, value FROM app_settings"))
        monthStartDay = normalizeMonthStartDay(
            settings.get("month_start_day", 1))
        refunds = settings.get(
            "card_refunds_offset_expenses", "0") == "1"
        income, expenses, savings, current = calculateSummary(
            movements, refunds)
        monthly = {}
        invalidDates = []
        for identifier, movementDate, movementType, description, cents, account in movements:
            if movementType not in ("Ingreso", "Gasto"):
                continue
            try:
                key = movementMonthKey(
                    movementDate, monthStartDay)
            except ValueError:
                invalidDates.append(identifier)
                continue
            values = monthly.setdefault(key, [0, 0])
            values[0 if movementType == "Ingreso" else 1] += cents
        projects = [
            {
                "id": row[0],
                "name": row[1],
                "budget": row[2],
                "status": row[3],
                "progress": row[4],
                "spent": row[5],
                "items": row[6],
            }
            for row in projectRows(connection)
        ]
        return {
            "database": path.name,
            "monthStartDay": monthStartDay,
            "totals": {
                "income": income,
                "expenses": expenses,
                "savings": savings,
                "profit": income - expenses,
                "current": current,
            },
            "months": [
                {
                    "month": month,
                    "income": values[0],
                    "expenses": values[1],
                    "profit": values[0] - values[1],
                }
                for month, values in sorted(
                    monthly.items(), reverse=True)
            ],
            "projects": projects,
            "movements": [
                {
                    "id": row[0],
                    "date": row[1],
                    "type": row[2],
                    "description": row[3],
                    "amount": row[4],
                    "account": row[5],
                }
                for row in movements[:max(1, limit)]
            ],
            "invalidDates": invalidDates,
        }
    finally:
        connection.close()
