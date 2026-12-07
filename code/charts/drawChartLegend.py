from arrangeChartLegend import arrangeChartLegend


def drawChartLegend(canvas, entries):
    canvas.delete("all")
    labels = [label for label, _, _ in entries]
    for index, ((label, color, disabled), (x, y)) in enumerate(
            zip(entries, arrangeChartLegend(canvas, labels))):
        tags = (f"legend-category:{index}",)
        canvas.create_rectangle(x + 4, y, x + 16, y + 12, fill="white", outline="#555555",
                                tags=(*tags, "legend-checkbox"))
        if not disabled:
            canvas.create_line(x + 6, y + 6, x + 9, y + 9, x + 14, y + 2,
                               fill="#0066cc", width=2, tags=(*tags, "legend-checkbox"))
        canvas.create_rectangle(x + 22, y, x + 36, y + 14,
                                fill="white" if disabled else color,
                                outline="#bbbbbb" if disabled else "",
                                tags=(*tags, "legend-color"))
        canvas.create_text(x + 42, y + 7, text=label, anchor="w",
                           fill="#999999" if disabled else "black",
                           tags=(*tags, "legend-name"))
