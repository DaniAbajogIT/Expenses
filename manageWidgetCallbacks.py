import tkinter as tk


def cancelWidgetAfter(widget, token):
    if token is not None:
        try:
            widget.after_cancel(token)
        except tk.TclError:
            pass
    return None


def clearWidgetAfter(widget, owner, attribute):
    setattr(
        owner, attribute,
        cancelWidgetAfter(widget, getattr(owner, attribute)))
