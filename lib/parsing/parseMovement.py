from parseBankAmount import parseBankAmount
from parseBankDate import parseBankDate


def findZeroType(titles, values):
    types = {"ingreso": "Ingreso", "income": "Ingreso", "gasto": "Gasto", "expense": "Gasto"}
    sourceTypes = [types.get(str(values[index]).strip().casefold()) for index, title in enumerate(titles)
                   if str(title).strip().casefold() in ("tipo", "type") and index < len(values)]
    return sourceTypes[0] if len(sourceTypes) == 1 and sourceTypes[0] else "Gasto"


def parseMovement(row, zeroType=None):
    rowNumber, movementDate, description, amount, account = row
    try:
        movementDate = parseBankDate(str(movementDate))
        if zeroType is None: zeroType = "Gasto"
        if zeroType not in ("Ingreso", "Gasto"): raise ValueError("The type must be income or expense.")
        cents = parseBankAmount(str(amount))
        description = str(description).strip()
        if not description: raise ValueError("The description is missing.")
        movementType = zeroType if cents == 0 else "Ingreso" if cents > 0 else "Gasto"
        return movementDate, movementType, description, abs(cents), str(account).strip()
    except ValueError as error:
        raise ValueError(f"Row {rowNumber} in the range: {error}") from error
