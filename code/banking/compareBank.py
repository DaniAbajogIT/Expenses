from collections import defaultdict, deque
from datetime import date
from difflib import SequenceMatcher
import re
import unicodedata


def compatibleDescriptions(left, right):
    left, right = left.strip(), right.strip()
    if " ".join(left.casefold().split()) == " ".join(right.casefold().split()): return True
    for short, long in ((left, right), (right, left)):
        if len(short) >= 8 and long.casefold().startswith(short.casefold() + "*"): return True
    def codes(text):
        return [code for code in re.findall(r"(?<![A-Z0-9])[A-Z0-9]{5,}(?![A-Z0-9])", text) if any(char.isdigit() for char in code)]
    leftCodes, rightCodes = codes(left), codes(right)
    sameCode = any(a.startswith(b) or b.startswith(a) for a in leftCodes for b in rightCodes)
    if leftCodes and rightCodes and not sameCode: return False
    if sameCode and left and right and left.split()[0].casefold() == right.split()[0].casefold(): return True
    def normalized(text):
        return "".join(char for char in unicodedata.normalize("NFKD", text.casefold()) if char.isalnum())
    left, right = normalized(left), normalized(right)
    return min(len(left), len(right)) >= 8 and SequenceMatcher(None, left, right, autojunk=False).ratio() >= 0.82


def compatibleAccounts(left, right):
    def ending(account):
        match = re.search(r"(?:\.{2,}|\u2026)\s*(\d{4})\b", account)
        return match.group(1) if match else None
    left, right = ending(left), ending(right)
    return not left or not right or left == right


def matchSimilar(snapshot, bankRows, matches, matched, sameDate):
    byAmount = defaultdict(list)
    for row in snapshot:
        if row[0] not in matched: byAmount[(row[2], row[4])].append(row)
    possible = {}
    candidateCounts = defaultdict(int)
    for index, (_, movement) in enumerate(bankRows):
        if index in matches: continue
        candidates = []
        for row in byAmount[(movement[1], movement[3])]:
            days = abs((date.fromisoformat(movement[0]) - date.fromisoformat(row[1])).days)
            if (days == 0 if sameDate else 0 < days <= 7) and compatibleDescriptions(movement[2], row[3]) and compatibleAccounts(movement[4], row[5]):
                candidates.append(row)
        possible[index] = candidates
        for row in candidates: candidateCounts[row[0]] += 1
    for index, candidates in possible.items():
        if len(candidates) != 1 or candidateCounts[candidates[0][0]] != 1: continue
        matches[index] = candidates[0][0]
        matched.add(matches[index])


def bankScope(connection, start, end):
    rows = connection.execute(
        "SELECT id, date, type, description, cents, account, duplicateAccepted FROM movements "
        "WHERE date >= ? AND date <= ? AND type IN ('Ingreso', 'Gasto') ORDER BY id",
        (start, end),
    ).fetchall()
    return tuple(rows)


def compareBank(connection, bankRows, start, end):
    snapshot = bankScope(connection, start, end)
    return snapshot, compareSnapshot(snapshot, bankRows)


def compareSnapshot(snapshot, bankRows):
    byMovement = defaultdict(deque)
    byAccount = defaultdict(deque)
    for row in snapshot:
        byMovement[row[1:5]].append(row)
        byAccount[row[1:6]].append(row)
    matched = set()
    remaining = []
    matches = {}
    for index, (rowNumber, movement) in enumerate(bankRows):
        candidates = byAccount[movement]
        if candidates:
            matches[index] = candidates.popleft()[0]
            matched.add(matches[index])
        else:
            remaining.append(index)
    for index in remaining:
        _, movement = bankRows[index]
        candidates = byMovement[movement[:4]]
        while candidates and candidates[0][0] in matched: candidates.popleft()
        if candidates:
            matches[index] = candidates.popleft()[0]
            matched.add(matches[index])
    matchSimilar(snapshot, bankRows, matches, matched, sameDate=True)
    bankDetails = defaultdict(list)
    byDetails = defaultdict(list)
    for index, (_, movement) in enumerate(bankRows):
        if index not in matches: bankDetails[movement[1:4]].append(index)
    for row in snapshot:
        if row[0] not in matched: byDetails[row[2:5]].append(row)
    for details, indexes in bankDetails.items():
        candidates = byDetails[details]
        if len(indexes) != 1 or len(candidates) != 1: continue
        index, identifier = indexes[0], candidates[0][0]
        matches[index] = identifier
        matched.add(identifier)
    matchSimilar(snapshot, bankRows, matches, matched, sameDate=False)
    bankResults = [("Already" if index in matches else "Add", rowNumber, movement, matches.get(index))
                   for index, (rowNumber, movement) in enumerate(bankRows)]
    extrasResults = [("Delete", row[0], row[1:6], None) for row in snapshot if row[0] not in matched]
    return bankResults + extrasResults


def projectBankChanges(snapshot, changes):
    removed = {reference for action, reference, _, _ in changes if action == "Delete"}
    projected = [row for row in snapshot if row[0] not in removed]
    identifier = max((row[0] for row in snapshot), default=0)
    for action, _, movement, _ in changes:
        if action != "Add": continue
        identifier += 1
        projected.append((identifier, *movement, 0))
    return tuple(projected)


def ambiguousBankChanges(differences):
    database = defaultdict(list)
    for index, (action, _, movement, _) in enumerate(differences):
        if action == "Delete": database[(movement[1], movement[3])].append((index, movement))
    ambiguous = set()
    for index, (action, _, movement, _) in enumerate(differences):
        if action != "Add": continue
        for otherIndex, other in database[(movement[1], movement[3])]:
            if not compatibleAccounts(movement[4], other[4]): continue
            days = abs((date.fromisoformat(movement[0]) - date.fromisoformat(other[0])).days)
            if movement[2] == other[2] or (days <= 7 and compatibleDescriptions(movement[2], other[2])):
                ambiguous.update((index, otherIndex))
    return ambiguous


def comparisonTotals(bankRows, snapshot, differences, cardRefunds):
    database = {row[0]: row[1:6] for row in snapshot}
    matches = {reference: match for action, reference, _, match in differences if action == "Already"}
    bankRefunds = set()
    databaseRefunds = set()
    if cardRefunds:
        matchedDatabase = set(matches.values())
        for reference, movement in bankRows:
            if movement[1] != "Ingreso": continue
            match = matches.get(reference)
            account = movement[4] or (database[match][4] if match is not None else "")
            if re.search(r"\b(?:visa|mastercard|tarjeta|card)\b", account, re.IGNORECASE):
                bankRefunds.add(reference)
                if match is not None: databaseRefunds.add(match)
        for identifier, movement in database.items():
            if identifier in matchedDatabase: continue
            if movement[1] == "Ingreso" and re.search(r"\b(?:visa|mastercard|tarjeta|card)\b", movement[4], re.IGNORECASE):
                databaseRefunds.add(identifier)
    bankIncome = sum(movement[3] for reference, movement in bankRows if movement[1] == "Ingreso" and reference not in bankRefunds)
    bankExpenses = sum(movement[3] for _, movement in bankRows if movement[1] == "Gasto") - sum(movement[3] for reference, movement in bankRows if reference in bankRefunds)
    dbIncome = sum(movement[3] for identifier, movement in database.items() if movement[1] == "Ingreso" and identifier not in databaseRefunds)
    dbExpenses = sum(movement[3] for movement in database.values() if movement[1] == "Gasto") - sum(database[identifier][3] for identifier in databaseRefunds)
    return bankIncome, bankExpenses, dbIncome, dbExpenses, bankRefunds, databaseRefunds


def applyBankChanges(connection, start, end, snapshot, differences):
    if connection.in_transaction:
        raise ValueError("The database has an unfinished transaction. Compare again after it completes.")
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        if bankScope(connection, start, end) != snapshot:
            raise ValueError("The database changed since the comparison. Compare again.")
        removals = [(reference,) for action, reference, _, _ in differences if action == "Delete"]
        connection.executemany("DELETE FROM movements WHERE id = ?", removals)
        known = set(connection.execute("SELECT date, type, description, cents, account FROM movements"))
        additions = []
        for action, _, movement, _ in differences:
            if action != "Add": continue
            additions.append((*movement, int(movement not in known)))
            known.add(movement)
        connection.executemany(
            "INSERT INTO movements (date, type, description, cents, account, duplicateAccepted) VALUES (?, ?, ?, ?, ?, ?)",
            additions,
        )
