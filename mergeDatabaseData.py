import sqlite3
from bisect import bisect_left
from pathlib import Path

from categoryReference import referenceMatches
from compareBank import compareSnapshot
from showConceptRules import normalizeConcept


def mergeActions(parent, child):
    parent = list(parent)
    snapshot = [(*movement, 0) for movement in parent]
    child = list(child)
    results = compareSnapshot(
        snapshot, [
            (index, movement[1:6])
            for index, movement in enumerate(child)])
    parentsById = {movement[0]: movement for movement in parent}
    for action, reference, _, matchedId in results:
        if action == "Delete": continue
        movement = child[reference]
        if action == "Add":
            yield "Add from child", movement, "Not present in parent"
            continue
        matched = parentsById[matchedId]
        if movement[1:6] == matched[1:6]:
            reason = f"Exact movement #{matchedId} exists in parent"
        elif movement[1:5] == matched[1:5]:
            reason = f"Movement #{matchedId} exists with another account"
        else:
            reason = f"Compatible movement #{matchedId} exists in parent"
        yield "Already", movement, reason


def mergePreviewRows(
        parent, actions, contextRadius=2, dateDescending=False):
    parent = sorted(parent, key=lambda row: (row[1], row[0]))
    dates = [movement[1] for movement in parent]
    contextIds = set()
    for _, movement, _ in actions:
        position = bisect_left(dates, movement[1])
        start = max(0, position - contextRadius)
        stop = min(len(parent), position + contextRadius)
        contextIds.update(
            movement[0] for movement in parent[start:stop])
    rows = [
        ("Context", movement, "Existing parent movement")
        for movement in parent if movement[0] in contextIds]
    rows.extend(actions)
    rows.sort(
        key=lambda row: (
            0 if row[0] == "Context" else 1,
            row[1][0]))
    return sorted(
        rows,
        key=lambda row: row[1][1],
        reverse=dateDescending)


def proposedMergeCategory(
        movement, childConcepts, childAssignments, parentAssignments,
        categoryNames, reference):
    concept = childConcepts.get(movement[0], movement[3])
    matches = set()
    canonical = {
        normalizeConcept(category): category for category in categoryNames}
    for text in (concept, movement[3]):
        for category in referenceMatches(text, reference):
            matches.add(canonical.get(normalizeConcept(category), category))
    if len(matches) == 1: return next(iter(matches))
    if matches: return ""
    return (
        childAssignments.get(concept, "")
        or childAssignments.get(movement[3], "")
        or parentAssignments.get(concept, "")
        or parentAssignments.get(movement[3], ""))


def loadDatabaseMergeData(path):
    path = Path(path).resolve()
    connection = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    try:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(movements)")}
        if not {"id", "date", "type", "description", "cents", "account"} <= columns:
            raise ValueError("The database is not in the Expenses format.")
        tables = {row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'")}
        categories = list(connection.execute(
            "SELECT name, color FROM concepts")) if "concepts" in tables else []
        assignments = dict(connection.execute(
            "SELECT description, category FROM concept_categories")) \
            if "concept_categories" in tables else {}
        known = {name for name, _ in categories}
        categories += [(name, "") for name in sorted(set(assignments.values()) - known)
                       if name]
        return {
            "movements": connection.execute(
                "SELECT id, date, type, description, cents, account "
                "FROM movements ORDER BY date, id").fetchall(),
            "categories": categories,
            "assignments": assignments,
            "concepts": dict(connection.execute(
                "SELECT movementId, concept FROM movement_concepts"))
                if "movement_concepts" in tables else {},
        }
    finally:
        connection.close()


def readDatabaseMergeData(connection):
    tables = {row[0] for row in connection.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table'")}
    categories = list(connection.execute(
        "SELECT name, color FROM concepts")) if "concepts" in tables else []
    assignments = dict(connection.execute(
        "SELECT description, category FROM concept_categories")) \
        if "concept_categories" in tables else {}
    concepts = dict(connection.execute(
        "SELECT movementId, concept FROM movement_concepts")) \
        if "movement_concepts" in tables else {}
    return {
        "movements": connection.execute(
            "SELECT id, date, type, description, cents, account "
            "FROM movements ORDER BY date, id").fetchall(),
        "categories": categories,
        "assignments": assignments,
        "concepts": concepts,
    }


def applyDatabaseMerge(connection, additions, categories, assignments, concepts):
    addedMovements = 0
    existingCategories = {row[0] for row in connection.execute(
        "SELECT name FROM concepts")}
    addedCategories = sum(name not in existingCategories for name, _ in categories)
    with connection:
        connection.executemany(
            "INSERT OR IGNORE INTO concepts (name, color) VALUES (?, ?)",
            categories)
        for movement in additions:
            cursor = connection.execute(
                "INSERT INTO movements (date, type, description, cents, account) "
                "VALUES (?, ?, ?, ?, ?)", movement[1:6])
            concept = concepts.get(movement[0], movement[3])
            category = (
                assignments.get(concept, "")
                or assignments.get(movement[3], ""))
            if category:
                connection.executemany(
                    "INSERT INTO concept_categories "
                    "(description, category) VALUES (?, ?) "
                    "ON CONFLICT(description) DO UPDATE SET category = excluded.category",
                    ((key, category)
                     for key in {concept, movement[3]}))
            concept = concepts.get(movement[0])
            if concept:
                connection.execute(
                    "INSERT INTO movement_concepts (movementId, concept) "
                    "VALUES (?, ?) "
                    "ON CONFLICT(movementId) DO UPDATE SET concept = excluded.concept",
                    (cursor.lastrowid, concept))
            addedMovements += 1
    return addedMovements, addedCategories
