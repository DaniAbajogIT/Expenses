from bisect import bisect_right
from datetime import date


def childWithinDays(parentDate, childDate, days=30):
    try:
        difference = (date.fromisoformat(childDate) -
                      date.fromisoformat(parentDate)).days
    except ValueError:
        return False
    return 0 <= difference <= days


def matchSplitMovements(parents, childMovements, allParents=None):
    parents = sorted(parents, key=lambda row: (row[1], row[0]))
    allParents = sorted(allParents or parents, key=lambda row: (row[1], row[0]))
    parentDates = [parent[1] for parent in parents]
    candidates = {parent[0]: [] for parent in parents}
    unassigned = []
    for movement in childMovements:
        position = bisect_right(parentDates, movement[1]) - 1
        if position < 0:
            unassigned.append(movement)
        else:
            parent = parents[position]
            nextParentDate = next(
                (row[1] for row in allParents
                 if (row[1], row[0]) > (parent[1], parent[0])), None)
            if nextParentDate is not None and movement[1] >= nextParentDate:
                unassigned.append(movement)
            else:
                candidates[parent[0]].append(movement)
    result = []
    for parent in parents:
        for movement in candidates[parent[0]]:
            result.append(
                (parent, movement[1], movement[3], movement[4], movement[5]))
    result += [(None, movement[1], movement[3], movement[4], movement[5])
               for movement in unassigned]
    return result
