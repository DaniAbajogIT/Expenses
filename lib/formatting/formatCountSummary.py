def formatCountSummary(counts, prefix=""):
    ordered = sorted(
        ((label, int(value)) for label, value in counts
         if value is not None),
        key=lambda item: -item[1])
    text = "  |  ".join(
        f"{label}: {value}" for label, value in ordered)
    return f"{prefix}{text}"
