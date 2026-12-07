import re


def isCardRefund(description, movementType, account):
    if movementType != "Ingreso": return False
    return bool(re.search(r"\b(?:visa|mastercard|tarjeta|card)\b", str(account), re.IGNORECASE)
                or re.search(r"\b(?:refund|reembolso|devoluci[oó]n|devolucion)\b",
                             str(description), re.IGNORECASE))
