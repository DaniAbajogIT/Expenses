import csv
import io


def parsePastedTable(text):
    text = text.lstrip("\ufeff")
    if not text.strip(): raise ValueError("Paste a table before continuing.")
    candidates = []
    for delimiter in ("\t", ";", ","):
        try:
            rows = list(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True))
        except csv.Error:
            continue
        header = next((row for row in rows if any(cell.strip() for cell in row)), None)
        if header and len(header) > 1: candidates.append((len(header), rows))
    if not candidates:
        raise ValueError("Could not read the table. Use tabs, semicolons or commas and check the quotes.")
    candidates.sort(key=lambda candidate: candidate[0], reverse=True)
    if len(candidates) > 1 and candidates[0][0] == candidates[1][0]:
        raise ValueError("The column separator is ambiguous. Use tabs or check the quotes.")
    width, rows = candidates[0]
    if any(len(row) > width for row in rows):
        raise ValueError("Some rows have more columns than the first. Check separators and quotes.")
    return rows
