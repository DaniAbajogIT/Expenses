columnNames = {
    "date": (
        "fecha", "date", "data", "fecha operación", "fecha de operación",
        "fecha valor", "data operació", "data valor"),
    "description": ("concepto", "descripción", "descripcion", "description", "detalle", "movimiento"),
    "amount": (
        "importe", "amount", "cantidad", "valor", "quantitat",
        "importe (eur)", "amount (eur)"),
    "account": ("cuenta", "account"),
}


def findHeaders(rows, choice):
    if choice.strip().casefold() != "auto":
        try:
            index = int(choice) - 1
        except ValueError:
            raise ValueError("Enter 'Auto' or the header row number.") from None
        if index < 0 or index >= len(rows): raise ValueError("The header row is outside the sheet.")
        return index
    for index, row in enumerate(rows[:100]):
        titles = {str(value).strip().casefold() for value in row}
        if all(titles.intersection(columnNames[key]) for key in ("date", "description", "amount")):
            return index
    raise ValueError("Date, description and amount headers were not found. Enter the header row number.")
