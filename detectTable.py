import re
import unicodedata

from findHeaders import columnNames
from parseBankAmount import parseBankAmount
from parseBankDate import parseBankDate


def normalized(text):
    return "".join(char for char in unicodedata.normalize("NFKD", str(text).strip().casefold()) if not unicodedata.combining(char))


def parses(parser, value):
    try:
        parser(str(value))
        return True
    except ValueError:
        return False


def headerNames():
    extra = {
        "date": (
            "data", "dia", "fecha contable", "fecha de movimiento",
            "data operacio", "data valor", "data moviment",
            "transaction date", "posting date"),
        "description": (
            "texto", "descripcion del movimiento",
            "concepto del movimiento", "concepte",
            "beneficiario", "merchant", "details"),
        "amount": (
            "total", "quantitat", "importe eur", "importe en eur",
            "transaction amount", "amount eur", "importe (eur)",
            "amount (eur)"),
        "account": ("cuenta bancaria", "bank account", "numero de cuenta", "iban"),
    }
    return {key: {normalized(name) for name in (*names, *extra[key])} for key, names in columnNames.items()}


def detectHeaders(rows, headerIndex):
    first = rows[headerIndex]
    dates = [index for index, value in enumerate(first) if parses(parseBankDate, value)]
    amounts = [index for index, value in enumerate(first) if parses(parseBankAmount, value)]
    if dates and any(index not in dates for index in amounts): return False
    names = headerNames()
    if any(normalized(value) in choices for value in first for choices in names.values()): return True
    if dates: return False
    if any(parses(parseBankDate, value) for row in rows[headerIndex + 1:headerIndex + 6] for value in row): return True
    return None


def detectColumns(titles, rows):
    names = headerNames()
    result = {}
    for key, choices in names.items():
        matches = [index for index, title in enumerate(titles) if normalized(title) in choices]
        if len(matches) == 1: result[key] = matches[0]
    used = set(result.values())
    values = [[str(row[index]).strip() for row in rows[:100] if index < len(row) and str(row[index]).strip()]
              for index in range(len(titles))]

    def choose(key, scores):
        if key in result or not scores: return
        scores.sort(key=lambda score: score[1])
        scores.sort(key=lambda score: score[0], reverse=True)
        if len(scores) > 1 and scores[0][0] == scores[1][0]: return
        result[key] = scores[0][1]
        used.add(scores[0][1])

    dateScores = [(sum(parses(parseBankDate, value) for value in column) / len(column), index)
                  for index, column in enumerate(values) if index not in used and column]
    dateOptions = [
        (score, index) for score, index in dateScores if score >= 0.8]
    if len(dateOptions) > 1:
        best = max(score for score, _ in dateOptions)
        tied = [(score, index) for score, index in dateOptions
                if score == best]
        dateOptions = ([min(tied, key=lambda option: option[1])]
                      if len(tied) > 1 else dateOptions)
    choose("date", dateOptions)
    accountScores = []
    for index, column in enumerate(values):
        if index in used or not column: continue
        ratio = sum(bool(re.search(r"(?:\.{2,}|…|\*{2,}|[xX]{2,})\s*\d{2,}\s*$", value)) for value in column) / len(column)
        if ratio >= 0.8: accountScores.append((ratio, index))
    choose("account", accountScores)
    amountScores = []
    for index, column in enumerate(values):
        if index in used or not column or normalized(titles[index]) in (
                "saldo", "balance", "id", "reference", "referencia",
                "fecha", "data", "date"): continue
        ratio = sum(parses(parseBankAmount, value) for value in column) / len(column)
        if ratio >= 0.8:
            evidence = sum(bool(re.search(r"[+\-,.€]", value)) for value in column) / len(column)
            amountScores.append(((ratio, evidence), index))
    choose("amount", amountScores)
    if "description" not in result:
        candidates = []
        for index, column in enumerate(values):
            if index in used or not column: continue
            text = [value for value in column if not parses(parseBankDate, value) and not parses(parseBankAmount, value)]
            if len(text) / len(column) >= 0.8:
                candidates.append((sum(map(len, text)) / len(text), index))
        candidates.sort(reverse=True)
        if len(candidates) == 1 or (len(candidates) > 1 and candidates[0][0] >= candidates[1][0] * 1.5):
            result["description"] = candidates[0][1]
    return result
