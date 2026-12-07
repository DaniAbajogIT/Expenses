import re


def parseNumber(text):
    match = re.fullmatch(r"([+-]?)(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{1,2}))?", text)
    if match:
        sign = -1 if match.group(1) == "-" else 1
        cents = int(match.group(2).replace(".", "")) * 100 + int((match.group(3) or "").ljust(2, "0"))
    else:
        match = re.fullmatch(r"([+-]?)(\d+)\.(\d{1,2})", text)
        if not match: raise ValueError("Invalid amount; use, for example, -1.234,56 €.")
        sign = -1 if match.group(1) == "-" else 1
        cents = int(match.group(2)) * 100 + int(match.group(3).ljust(2, "0"))
    if cents > 999999999999: raise ValueError("The amount must have at most ten integer digits.")
    return sign * cents


def parseBankAmount(text):
    text = str(text).strip().replace("\u00a0", "").replace("\u2212", "-")
    text = re.sub(r"(?i)(?:eur|€)", "EUR", text)
    numbers = [value for part in text.split("EUR")
               for value in re.findall(
                   r"[+-]?\d[\d.,]*", re.sub(r"\s+", "", part))]
    if not numbers:
        raise ValueError("Invalid amount; use, for example, -1.234,56 €.")
    values = [parseNumber(value) for value in numbers]
    if len(set(values)) != 1:
        raise ValueError("The amount contains different repeated values.")
    return values[0]
