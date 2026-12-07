import json


DEFAULT_UNITS = (
    "units", "ml", "cl", "l", "liters", "mm", "cm", "m", "m2",
    "m3", "g", "kg", "hours", "days", "pieces", "pairs",
    "packages", "boxes", "rolls")


def normalizeUnit(name):
    return " ".join(str(name).split())


def unitNames(connection):
    custom = []
    row = connection.execute(
        "SELECT value FROM app_settings WHERE key = 'product_units'"
        ).fetchone()
    if row is not None:
        try:
            values = json.loads(row[0])
            if isinstance(values, list):
                custom = [
                    normalizeUnit(value) for value in values
                    if normalizeUnit(value)]
        except (TypeError, ValueError):
            custom = []
    existing = [
        row[0] for row in connection.execute(
            "SELECT magnitude FROM products WHERE trim(magnitude) != '' "
            "UNION SELECT magnitude FROM movement_items "
            "WHERE trim(magnitude) != ''")]
    result = []
    for value in (*DEFAULT_UNITS, *custom, *existing):
        value = normalizeUnit(value)
        if value and not any(
                saved.casefold() == value.casefold()
                for saved in result):
            result.append(value)
    return result


def saveUnit(connection, name):
    name = normalizeUnit(name)
    if not name:
        raise ValueError("Enter a unit.")
    known = unitNames(connection)
    if any(value.casefold() == name.casefold() for value in known):
        return next(
            value for value in known
            if value.casefold() == name.casefold())
    custom = [
        value for value in known
        if value not in DEFAULT_UNITS]
    custom.append(name)
    with connection:
        connection.execute(
            "INSERT INTO app_settings (key, value) VALUES "
            "('product_units', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (json.dumps(custom, ensure_ascii=False),))
    return name
