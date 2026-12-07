import re
import unicodedata
from datetime import date, datetime, timedelta


def parseBankDate(text):
    text = "".join(char for char in unicodedata.normalize("NFKD", text.strip().casefold()) if not unicodedata.combining(char))
    today = date.today()
    if text in ("hoy", "today"): return today.isoformat()
    if text in ("ayer", "yesterday"): return (today - timedelta(days=1)).isoformat()
    text = re.sub(
        r"^(?:hoy|ayer|today|yesterday|lun|lunes|mar|martes|mie|miercoles|jue|jueves|vie|viernes|sab|sabado|dom|domingo|mon|monday|tue|tuesday|wed|wednesday|thu|thursday|fri|friday|sat|saturday|sun|sunday)\.?\s+(?=\d)",
        "", text,
    )
    for formatText in ("%d/%m/%Y", "%Y-%m-%d", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(text, formatText).date().isoformat()
        except ValueError:
            continue
    aliases = (
        ("ene", "enero", "jan", "january"), ("feb", "febrero", "february"), ("mar", "marzo", "march"),
        ("abr", "abril", "apr", "april"), ("may", "mayo"), ("jun", "junio", "june"),
        ("jul", "julio", "july"), ("ago", "agosto", "aug", "august"),
        ("sep", "set", "sept", "septiembre", "setiembre", "september"),
        ("oct", "octubre", "october"), ("nov", "noviembre", "november"), ("dic", "diciembre", "dec", "december"),
    )
    months = {name: index for index, names in enumerate(aliases, 1) for name in names}
    match = re.fullmatch(r"(\d{1,2})[/-](\d{1,2})(?:[/-](\d{4}))?", text)
    if match:
        try:
            return date(int(match.group(3) or today.year), int(match.group(2)), int(match.group(1))).isoformat()
        except ValueError:
            pass
    monthNames = "|".join(sorted(months, key=lambda value: (-len(value), value)))
    match = re.fullmatch(
        rf"(\d{{1,2}})\s*(?:de\s*)?({monthNames})\.?"
        rf"(?:\s*({monthNames})\.?)?(?:\s*(\d{{4}}))?", text)
    if match:
        try:
            month = months[match.group(2)]
            repeated = match.group(3)
            if repeated and months[repeated] != month: raise ValueError
            return date(int(match.group(4) or today.year), month,
                        int(match.group(1))).isoformat()
        except ValueError:
            pass
    raise ValueError("Invalid date; use YYYY-MM-DD, YYYY-MM-DD HH:MM:SS, DD/MM/YYYY, '19 Nov' or 'Hoy'.")
