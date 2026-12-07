from dataclasses import dataclass, replace
from datetime import date


lastDay = date.max.toordinal()
openEnd = lastDay + 1


@dataclass
class BudgetPeriod:
    key: int
    start: int
    end: int
    name: str
    autoEnd: bool
    sourceId: int | None = None


def parsePeriodStart(value):
    return date.fromisoformat(value).toordinal() if value else 0


def parsePeriodEnd(value):
    return date.fromisoformat(value).toordinal() if value else openEnd


def formatPeriodStart(value):
    return date.fromordinal(value).isoformat() if value else None


def formatPeriodEnd(value):
    return date.fromordinal(value).isoformat() if value < openEnd else None


def updateAutomaticEnds(periods):
    for period in periods:
        if period.start > lastDay: raise ValueError("There are no dates available to move the overlapping budgets.")
        if not period.autoEnd: continue
        following = [other.start for other in periods
                     if other.key != period.key and max(1, other.start) > max(1, period.start)]
        period.end = min(following) - 1 if following else openEnd
        if period.end < max(1, period.start):
            raise ValueError("There is no date available before the next budget.")


def planBudgetPeriods(rows, periodId, startDate, endDate, autoEnd, name):
    original = [BudgetPeriod(identifier, parsePeriodStart(start), parsePeriodEnd(end), storedName, bool(automatic))
                for identifier, start, end, storedName, automatic in rows]
    current = next((period for period in original if period.key == periodId), None)
    if periodId is not None and current is None: raise ValueError("This budget no longer exists.")
    start = parsePeriodStart(startDate)
    end = parsePeriodEnd(endDate)
    nextKey = min([0, *(period.key for period in original)]) - 1
    target = BudgetPeriod(periodId if periodId is not None else nextKey, start, end, name, autoEnd)
    if periodId is None: nextKey -= 1
    others = [replace(period) for period in original if period.key != periodId]
    if current and current.start == start and current.autoEnd == autoEnd and (autoEnd or current.end == end):
        return [*others, replace(current, name=name)], [], False

    periods = [*others, target]
    updateAutomaticEnds(periods)
    if target.autoEnd and any(max(1, other.start) == max(1, target.start) for other in others):
        target.end = max(1, target.start)
    if target.end < max(1, target.start): raise ValueError("The budget has no valid dates.")
    originalOverlap = any(
        other.start <= target.end and target.start <= other.end
        for other in original if other.key != periodId)
    conflicts = [other for other in others if other.start <= target.end and target.start <= other.end]
    changed = [other for other in others if other not in conflicts]
    displaced = []
    cloneKey = nextKey
    for other in conflicts:
        before = max(1, other.start) < max(1, target.start)
        after = other.end > target.end
        if before:
            changed.append(replace(other, end=target.start - 1))
        if after:
            suffix = replace(other, start=target.end + 1)
            if before:
                suffix = replace(suffix, key=cloneKey, sourceId=other.key)
                cloneKey -= 1
            changed.append(suffix)
        if not before and not after: displaced.append(other)

    if displaced:
        if target.end >= lastDay: raise ValueError("There are no dates available to move the overlapping budgets.")
        future = sorted((period for period in changed if period.start > target.end), key=lambda period: (period.start, period.key))
        changed = [period for period in changed if period.start <= target.end]
        cursor = target.end + 1
        for period in sorted(displaced, key=lambda item: (item.start, item.key)) + future:
            newStart = max(cursor, period.start)
            duration = period.end - max(1, period.start)
            newEnd = openEnd if period.end == openEnd else newStart + duration
            if newStart > lastDay or newEnd > lastDay and newEnd != openEnd:
                raise ValueError("There are no dates available to move the overlapping budgets.")
            if period.end != openEnd and newEnd == openEnd:
                raise ValueError("There are no dates available to move the overlapping budgets.")
            changed.append(replace(period, start=newStart, end=newEnd))
            cursor = newEnd + 1

    planned = [*changed, target]
    updateAutomaticEnds(planned)
    if any(other.start <= target.end and target.start <= other.end for other in planned if other.key != target.key):
        raise ValueError("The requested budget cannot be fitted into the available dates.")
    updates = []
    for old in original:
        if old.key == periodId: continue
        pieces = [period for period in planned if period.key == old.key or period.sourceId == old.key]
        if len(pieces) != 1 or pieces[0] != old:
            updates.append((old, pieces))
    needsWarning = bool(conflicts) or (periodId is not None and originalOverlap)
    return planned, updates, needsWarning
