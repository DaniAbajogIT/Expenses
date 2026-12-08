from getAcceptedDuplicates import getAcceptedDuplicates
from getMovements import getMovements
from validateDate import validateDate


def loadApplicationState(connection):
    movements = getMovements(connection)
    movementConcepts = dict(connection.execute(
        "SELECT movementId, concept FROM movement_concepts"))
    splitMovementIds = dict(connection.execute(
        "SELECT createdMovementId, movementId "
        "FROM decomposition_created_movements"))
    splitOriginalConcepts = dict(connection.execute(
        "SELECT movementId, "
        "CASE WHEN originalConcept != '' THEN originalConcept "
        "ELSE description END "
        "FROM decomposition_original_movements"))
    correctionRows = connection.execute(
        "SELECT expenseMovementId, incomeMovementId, expenseCents "
        "FROM income_corrections").fetchall()
    incomeCorrectionTargets = {
        expenseId: incomeId
        for expenseId, incomeId, _ in correctionRows}
    incomeCorrectionSources = {}
    for expenseId, incomeId, expenseCents in correctionRows:
        incomeCorrectionSources.setdefault(incomeId, []).append(
            (expenseId, expenseCents))
    categories = dict(connection.execute(
        "SELECT description, category FROM concept_categories"))
    movementsByDescription = {}
    movementsById = {}
    for movement in movements:
        movementsByDescription.setdefault(movement[3], []).append(movement)
        movementsById[movement[0]] = movement
    adjustment = sum(
        movement[4] for movement in movements
        if movement[2] == "Ajuste de saldo")
    return {
        "movements": movements,
        "movementConcepts": movementConcepts,
        "splitMovementIds": splitMovementIds,
        "splitOriginalConcepts": splitOriginalConcepts,
        "incomeCorrectionTargets": incomeCorrectionTargets,
        "incomeCorrectionSources": incomeCorrectionSources,
        "categories": categories,
        "acceptedDuplicates": getAcceptedDuplicates(connection),
        "movementsByDescription": movementsByDescription,
        "movementsById": movementsById,
        "adjustment": adjustment,
    }


def filterMovementPeriod(movements, start, end):
    if not start and not end: return list(movements), []
    result = []
    invalidDates = []
    for movement in movements:
        try:
            movementDate = validateDate(movement[1])
        except ValueError:
            invalidDates.append(movement[0])
            result.append(movement)
            continue
        if ((start and movementDate < start)
                or (end and movementDate > end)):
            continue
        result.append(movement)
    return result, invalidDates
