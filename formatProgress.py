def formatProgress(value):
    value = min(value, 99.99) if value < 100 else value
    return f"{value:.2f}".rstrip("0").rstrip(".") + "%"
