import ctypes
import re
from ctypes import wintypes


class Rect(ctypes.Structure):
    _fields_ = [
        ("left", wintypes.LONG), ("top", wintypes.LONG),
        ("right", wintypes.LONG), ("bottom", wintypes.LONG),
    ]


def restoreWindowGeometry(window, saved):
    geometry = saved["geometry"]
    match = re.fullmatch(
        r"(\d+)x(\d+)\+(-?\d+)\+(-?\d+)", geometry)
    if not match: raise ValueError("The saved window geometry is invalid.")
    width, height, left, top = map(int, match.groups())
    bounds = monitorBounds()
    monitor = next(
        (rect for rect in bounds if rectanglesIntersect(
            left, top, width, height, *rect)),
        next((rect for rect in bounds
              if rect[0] <= 0 < rect[2] and rect[1] <= 0 < rect[3]),
             bounds[0]))
    screenLeft, screenTop, screenRight, screenBottom = monitor
    width = min(width, screenRight - screenLeft)
    height = min(height, screenBottom - screenTop)
    left = min(max(left, screenLeft), screenRight - width)
    top = min(max(top, screenTop), screenBottom - height)
    window.geometry(f"{width}x{height}+{left}+{top}")
    if saved["state"] == "zoomed": window.state("zoomed")
    else: window.state("normal")


def rectanglesIntersect(left, top, width, height, screenLeft,
                        screenTop, screenRight, screenBottom):
    return (left < screenRight and left + width > screenLeft
            and top < screenBottom and top + height > screenTop)


def monitorBounds():
    try:
        monitors = []
        monitorCallback = ctypes.WINFUNCTYPE(
            wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC,
            ctypes.POINTER(Rect), wintypes.LPARAM)

        @monitorCallback
        def collect(_monitor, _context, _rect, _data):
            monitors.append((
                _rect.contents.left, _rect.contents.top,
                _rect.contents.right, _rect.contents.bottom))
            return True

        ctypes.WinDLL("user32").EnumDisplayMonitors(
            None, None, collect, 0)
        if monitors: return monitors
    except (AttributeError, OSError):
        pass
    return [(0, 0, 1920, 1080)]
