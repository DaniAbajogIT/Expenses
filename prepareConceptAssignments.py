def prepareConceptGroups(
        movements, movementConcepts, grouped):
    effectiveOriginals = {}
    movementIds = {}
    movementTypes = {}
    for movement in movements:
        effective = movementConcepts.get(
            movement[0], movement[3])
        effectiveOriginals.setdefault(effective, set()).add(
            movement[3])
        movementIds.setdefault(effective, set()).add(movement[0])
        movementTypes.setdefault(movement[3], set()).add(
            movement[2])
    conceptMembers = {
        name: {
            original for member in members
            for original in effectiveOriginals.get(member, ())}
        for name, members in grouped.items()}
    conceptMovementIds = {
        name: {
            movementId for member in members
            for movementId in movementIds.get(member, ())}
        for name, members in grouped.items()}
    return conceptMembers, conceptMovementIds, movementTypes
