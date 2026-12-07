from parseAmount import parseAmount
from validateDate import validateDate


movementTypes = ("Ingreso", "Gasto", "Ahorro", "Retirada de ahorro")
movementLabels = dict(zip(movementTypes, ("Income", "Expense", "Savings", "Savings withdrawal")))
movementLabels["Ajuste de saldo"] = "Balance adjustment"


def saveMovement(connection, movementDate, movementType, description, amount):
    movementDate = validateDate(movementDate.strip())
    if movementType not in movementTypes: raise ValueError("Select a movement type.")
    description = description.strip()
    if not description: raise ValueError("Enter a description.")
    cents = parseAmount(amount)
    with connection:
        connection.execute(
            "INSERT INTO movements (date, type, description, cents) VALUES (?, ?, ?, ?)",
            (movementDate, movementType, description, cents),
        )
