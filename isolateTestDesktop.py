import os
import threading
import uuid


testDesktop = threading.local()


def isolateTestDesktop():
    if os.name != "nt" or getattr(testDesktop, "handle", None): return
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.CreateDesktopW.argtypes = [
        wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPVOID,
        wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID]
    user32.CreateDesktopW.restype = wintypes.HANDLE
    user32.SetThreadDesktop.argtypes = [wintypes.HANDLE]
    user32.SetThreadDesktop.restype = wintypes.BOOL
    user32.CloseDesktop.argtypes = [wintypes.HANDLE]
    user32.CloseDesktop.restype = wintypes.BOOL
    desktop = user32.CreateDesktopW(
        f"ExpensesTest_{uuid.uuid4().hex}", None, None, 0, 0x01ff, None)
    if not desktop: raise ctypes.WinError(ctypes.get_last_error())
    if not user32.SetThreadDesktop(desktop):
        error = ctypes.get_last_error()
        user32.CloseDesktop(desktop)
        raise ctypes.WinError(error)
    testDesktop.handle = desktop  # The desktop must remain open while the thread uses it.
