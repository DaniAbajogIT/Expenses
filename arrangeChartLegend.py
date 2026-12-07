from tkinter import font


def arrangeChartLegend(canvas, labels):
    height = max(1, canvas.winfo_height())
    rows = max(1, (height - 4) // 24)
    labelFont = font.nametofont("TkDefaultFont", root=canvas)
    positions = []
    left = 0
    for start in range(0, len(labels), rows):
        column = labels[start:start + rows]
        positions.extend((left, index * 24 + 4) for index in range(len(column)))
        left += max(170, max(labelFont.measure(str(label)) for label in column) + 52)
    canvas.configure(scrollregion=(0, 0, max(170, left), height))
    return positions
