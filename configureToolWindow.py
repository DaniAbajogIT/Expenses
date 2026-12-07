import tkinter as tk


def configureToolWindow(window, title, geometry=None):
    window.title(title)
    window.resizable(True, True)
    parent = window.master.winfo_toplevel()
    if geometry:
        window.geometry(geometry)
        widthText, heightText = geometry.split("+")[0].split("x")
        requestedWidth = int(widthText)
        requestedHeight = int(heightText)
    else:
        width = min(1280, max(
            960, (parent.winfo_width() or
                  parent.winfo_reqwidth()) - 80))
        height = min(780, max(
            600, (parent.winfo_height() or
                  parent.winfo_reqheight()) - 100))
        window.geometry(f"{width}x{height}")
        requestedWidth, requestedHeight = width, height
    window._toolWindowWidth = requestedWidth
    window._toolWindowHeight = requestedHeight
    window.minsize(720, 440)
    scheduleToolWindowPlacement(window)
    return window


def placeToolWindow(window):
    try:
        if not window.winfo_exists(): return
    except tk.TclError:
        return
    window.resizable(True, True)
    try:
        window.transient("")
        window.attributes("-toolwindow", False)
    except tk.TclError:
        pass
    parent = window.master.winfo_toplevel()
    screenWidth = window.winfo_screenwidth()
    screenHeight = window.winfo_screenheight()
    margin = 20
    requestedSize = window.geometry().split("+")[0].split("x")
    requestedWidth = getattr(
        window, "_toolWindowWidth",
        int(requestedSize[0]) if requestedSize else 0)
    requestedHeight = getattr(
        window, "_toolWindowHeight",
        int(requestedSize[1]) if len(requestedSize) > 1 else 0)
    width = min(
        max(
            window.winfo_width(), window.winfo_reqwidth(),
            requestedWidth),
        max(320, screenWidth - margin))
    height = min(
        max(
            window.winfo_height(), window.winfo_reqheight(),
            requestedHeight),
        max(240, screenHeight - margin))
    minimumWidth, minimumHeight = window.wm_minsize()
    window.minsize(
        min(minimumWidth, width),
        min(minimumHeight, height))
    left = parent.winfo_x()
    top = parent.winfo_y()
    x = left + max(0, (parent.winfo_width() - width) // 2)
    y = top + max(0, (parent.winfo_height() - height) // 2)
    x = min(
        max(margin // 2, x),
        max(margin // 2, screenWidth - width - margin // 2))
    y = min(
        max(margin // 2, y),
        max(margin // 2, screenHeight - height - margin // 2))
    window.geometry(f"{width}x{height}+{x}+{y}")
    window.deiconify()
    window.lift()
    window.focus_force()


def scheduleToolWindowPlacement(window):
    window.withdraw()
    pending = window.after_idle(placeToolWindow, window)
    def cancel(event):
        if event.widget is not window: return
        try: window.after_cancel(pending)
        except tk.TclError: pass
    window.bind("<Destroy>", cancel, add="+")
    return pending
