from calendar import monthrange
from datetime import date, timedelta


def normalizeMonthStartDay(day):
    try: day = int(day)
    except (TypeError, ValueError): return 1
    return min(31, max(1, day))


def monthStartDate(year, month, day):
    return date(
        year, month, min(
            normalizeMonthStartDay(day),
            monthrange(year, month)[1]))


def adjacentMonth(year, month, offset):
    index = year * 12 + month - 1 + offset
    nextYear, nextMonth = divmod(index, 12)
    return nextYear, nextMonth + 1


def dominantMonthKey(start, startDay=1):
    year, month = adjacentMonth(
        start.year, start.month, 1)
    end = monthStartDate(
        year, month, startDay) - timedelta(days=1)
    days = (end - start).days + 1
    firstDays = min(days, monthrange(start.year, start.month)[1] - start.day + 1)
    return (end if days - firstDays >= firstDays else start).isoformat()[:7]


def movementMonthKey(value, startDay=1):
    current = value if isinstance(value, date) else date.fromisoformat(value)
    currentStart = monthStartDate(
        current.year, current.month, startDay)
    if current >= currentStart:
        start = currentStart
    else:
        year, month = adjacentMonth(
            current.year, current.month, -1)
        start = monthStartDate(year, month, startDay)
    return dominantMonthKey(start, startDay)


def monthKeyRange(key, startDay=1):
    year, month = map(int, key.split("-"))
    candidates = (
        monthStartDate(year, month, startDay),
        monthStartDate(
            *adjacentMonth(year, month, -1), startDay))
    start = next(
        (candidate for candidate in candidates
         if dominantMonthKey(candidate, startDay) == key),
        candidates[0])
    end = monthStartDate(
        *adjacentMonth(
            start.year, start.month, 1),
        startDay) - timedelta(days=1)
    return start.isoformat(), end.isoformat()
