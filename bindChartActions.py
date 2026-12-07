def cancelChartActions(canvas):
    schedule = getattr(canvas, "chartClickSchedule", None)
    if schedule is None: return
    canvas.after_cancel(schedule)
    canvas.chartClickSchedule = None


def bindChartActions(canvas, tag, onSingle, onDouble=None):
    if not hasattr(canvas, "chartClickSchedule"):
        canvas.chartClickSchedule = None
        def cleanup(event):
            if event.widget is canvas: cancelChartActions(canvas)
        canvas.bind("<Destroy>", cleanup, add="+")

    def single(event):
        cancelChartActions(canvas)
        if onDouble is None:
            onSingle()
        else:
            def invoke():
                canvas.chartClickSchedule = None
                onSingle()
            canvas.chartClickSchedule = canvas.after(500, invoke)
        return "break"

    def double(event):
        cancelChartActions(canvas)
        onDouble()
        return "break"

    canvas.tag_bind(tag, "<Button-1>", single)
    if onDouble is not None:
        canvas.tag_bind(tag, "<Double-Button-1>", double)
