import tkinter as tk


def scheduleProductDialogGrab(window):
    schedule = None

    def grab():
        nonlocal schedule
        schedule = None
        if not window.winfo_exists(): return
        try: window.grab_set()
        except tk.TclError: pass

    def cancel(event):
        nonlocal schedule
        if event.widget is window and schedule is not None:
            window.after_cancel(schedule)
            schedule = None

    schedule = window.after_idle(grab)
    window.bind("<Destroy>", cancel, add="+")
