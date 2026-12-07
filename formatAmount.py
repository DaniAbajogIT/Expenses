def formatAmount(cents):
    sign = "-" if cents < 0 else ""
    value = abs(cents)
    return f"{sign}{value // 100},{value % 100:02d} €"


def formatWholeAmount(cents):
    sign = "-" if cents < 0 else ""
    whole = (abs(int(cents)) + 50) // 100
    return f"{sign}{whole} €"
