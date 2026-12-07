from decimal import Decimal


def splitSmallRows(rows, percentage):
    total = sum(row[1] for row in rows)
    if not total: return list(rows), []
    small = [row for row in rows if Decimal(row[1]) * 100 < Decimal(total) * percentage]
    retained = [row for row in rows if Decimal(row[1]) * 100 >= Decimal(total) * percentage]
    return retained, small


def groupedLabel(rows):
    label = "Varios"
    names = {row[0].casefold() for row in rows}
    while label.casefold() in names: label += " (grouped)"
    return label


def groupCatalogRows(rows, percentage):
    retained, small = splitSmallRows(rows, percentage)
    if not small: return retained
    label = groupedLabel(rows)
    retained.append((label, sum(amount for _, amount in small)))
    return retained
