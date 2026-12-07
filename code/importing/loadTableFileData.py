import csv
import io
from datetime import date, datetime, time
from pathlib import Path

from detectTable import parses
from parseBankAmount import parseBankAmount
from parseBankDate import parseBankDate


def tableValue(value):
    if isinstance(value, (date, datetime)): return value.isoformat()
    if isinstance(value, time): return value.isoformat()
    return "" if value is None else str(value)


def readTextTable(path):
    return Path(path).read_text(encoding="utf-8-sig")


def readExcelTable(path):
    from openpyxl import load_workbook

    workbook = load_workbook(path, data_only=True, read_only=False)
    tables = [
        (sheet, table)
        for sheet in workbook.worksheets
        for table in sheet.tables.values()]
    if len(tables) == 1:
        sheet, table = tables[0]
        minimumColumn, minimumRow, maximumColumn, maximumRow = \
            tableRange(table.ref)
        rows = list(sheet.iter_rows(
            min_row=minimumRow, max_row=maximumRow,
            min_col=minimumColumn, max_col=maximumColumn,
            values_only=True))
    else:
        sheets = [
            sheet for sheet in workbook.worksheets
            if any(value is not None for row in sheet.iter_rows(
                values_only=True) for value in row)]
        if len(sheets) != 1:
            raise ValueError(
                "The Excel file must contain one non-empty table "
                "or one non-empty sheet.")
        sheet = sheets[0]
        rows = list(sheet.iter_rows(values_only=True))
    workbook.close()
    rows = trimRows(rows)
    if len(tables) != 1: rows = findExcelTable(rows)
    if not rows: raise ValueError(
        "The Excel file contains no table data.")
    return writeTable(rows)


def tableRange(reference):
    from openpyxl.utils.cell import range_boundaries
    return range_boundaries(reference)


def trimRows(rows):
    rows = [
        tuple(tableValue(value) for value in row)
        for row in rows]
    while rows and not any(rows[0]): rows.pop(0)
    while rows and not any(rows[-1]): rows.pop()
    if not rows: return []
    columns = [
        index for index in range(max(map(len, rows)))
        if any(index < len(row) and row[index] for row in rows)]
    if not columns: return []
    first, last = min(columns), max(columns)
    return [
        tuple(
            row[index] if index < len(row) else ""
            for index in range(first, last + 1))
        for row in rows]


def findExcelTable(rows):
    candidates = []
    for headerIndex, header in enumerate(rows):
        columns = [index for index, value in enumerate(header) if value]
        if len(columns) < 3: continue
        first, last = min(columns), max(columns)
        data = []
        for row in rows[headerIndex + 1:]:
            if not any(row[first:last + 1]):
                if data: break
                continue
            data.append(row[first:last + 1])
            if len(data) >= 500: break
        if not data: continue
        dates = []
        amounts = []
        descriptions = []
        fill = 0
        for column in range(first, last + 1):
            values = [
                row[column] if column < len(row) else ""
                for row in rows[headerIndex + 1:
                               headerIndex + 1 + len(data)]
                if len(data)]
            populated = [str(value).strip() for value in values if value]
            if not populated: continue
            ratio = len(populated) / len(values)
            fill += sum(bool(value) for value in values)
            dateRatio = sum(
                parses(parseBankDate, value)
                for value in populated) / len(populated)
            amountRatio = sum(
                parses(parseBankAmount, value)
                for value in populated) / len(populated)
            textRatio = sum(
                any(character.isalpha() for character in value)
                for value in populated) / len(populated)
            if dateRatio >= 0.8: dates.append((dateRatio, column))
            if amountRatio >= 0.8 and dateRatio < 0.8:
                amounts.append((amountRatio, column))
            if textRatio >= 0.8:
                descriptions.append((
                    sum(map(len, populated)) / len(populated),
                    column))
        if not dates or not amounts or not descriptions: continue
        keywords = sum(
            any(word in tableValue(header[index]).casefold()
                for word in (
                    "fecha", "date", "data", "concept",
                    "descripcion", "description", "movimiento",
                    "importe", "amount", "valor", "divisa"))
            for index in columns)
        fillRatio = fill / max(
            1, (last - first + 1) * len(data))
        candidates.append((
            keywords, fillRatio, len(data), len(columns),
            headerIndex, first, last))
    if not candidates:
        return rows
    _, _, _, _, headerIndex, first, last = max(
        candidates, key=lambda candidate: candidate[:5])
    result = []
    for row in rows[headerIndex:]:
        values = tuple(
            row[index] if index < len(row) else ""
            for index in range(first, last + 1))
        if result and not any(values): break
        result.append(values)
    return result


def writeTable(rows):
    output = io.StringIO(newline="")
    writer = csv.writer(
        output, delimiter="\t", lineterminator="\n")
    writer.writerows(rows)
    return output.getvalue()


def loadTableData(path):
    path = Path(path)
    if path.suffix.casefold() == ".xlsx":
        return readExcelTable(path)
    if path.suffix.casefold() in (".csv", ".tsv", ".txt"):
        return readTextTable(path)
    raise ValueError(
        "Unsupported table file. Use CSV, TSV, TXT or XLSX.")
