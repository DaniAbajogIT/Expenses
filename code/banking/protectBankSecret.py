import base64
import ctypes
from ctypes import wintypes


class DataBlob(ctypes.Structure):
    fields = [
        ("size", wintypes.DWORD),
        ("data", ctypes.POINTER(ctypes.c_char)),
    ]


def makeBlob(value):
    buffer = ctypes.create_string_buffer(value)
    return DataBlob(len(value), ctypes.cast(
        buffer, ctypes.POINTER(ctypes.c_char))), buffer


def protectBankSecret(value):
    source, sourceBuffer = makeBlob(value.encode("utf-8"))
    target = DataBlob()
    if not ctypes.windll.crypt32.CryptProtectData(
            ctypes.byref(source), None, None, None, None, 0,
            ctypes.byref(target)):
        raise OSError(ctypes.get_last_error())
    try:
        return base64.b64encode(ctypes.string_at(
            target.data, target.size)).decode("ascii")
    finally:
        ctypes.windll.kernel32.LocalFree(target.data)


def unprotectBankSecret(value):
    source, sourceBuffer = makeBlob(base64.b64decode(value))
    target = DataBlob()
    if not ctypes.windll.crypt32.CryptUnprotectData(
            ctypes.byref(source), None, None, None, None, 0,
            ctypes.byref(target)):
        raise OSError(ctypes.get_last_error())
    try:
        return ctypes.string_at(
            target.data, target.size).decode("utf-8")
    finally:
        ctypes.windll.kernel32.LocalFree(target.data)
