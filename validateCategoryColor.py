import re


def validateCategoryColor(value):
    color = str(value).strip()
    if not color: return ""
    if not re.fullmatch(r"#?[0-9a-fA-F]{6}", color):
        raise ValueError("Category color must be a 6-digit hex value such as #2468AC.")
    return f"#{color.lstrip('#').upper()}"
