import re


def parseAmount(text):
    text = text.strip().replace(",", ".")
    if not re.fullmatch(r"\d{1,10}(?:\.\d{1,2})?", text):
        raise ValueError("Enter a positive amount with up to two decimals and no thousands separator.")
    integer, _, decimal = text.partition(".")
    cents = int(integer) * 100 + int(decimal.ljust(2, "0"))
    if cents <= 0: raise ValueError("The amount must be greater than zero.")
    return cents
