def findDuplicateGroups(movements):
    groups = {}
    for movement in movements:
        groups.setdefault(movement[1:5], []).append(movement)
    return [group for group in groups.values() if len(group) > 1]
