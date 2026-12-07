import unicodedata
import tkinter as tk


def categoryText(value):
    normalized = unicodedata.normalize("NFKD", str(value).casefold())
    return "".join(
        character for character in normalized
        if not unicodedata.combining(character))


def bindCategoryPopup(editor, getValues, showMatches=True, preserveOrder=False, matchWords=False):
    cachedValues = ()
    normalizedValues = ()
    def filterValues(event):
        nonlocal cachedValues, normalizedValues
        if event.keysym in (
                "Return", "KP_Enter", "Escape", "Up", "Down", "Left", "Right", "Tab"):
            return
        text = editor.get()
        needle = categoryText(text)
        values = tuple(dict.fromkeys(getValues()))
        if values != cachedValues:
            cachedValues = values
            normalizedValues = tuple(
                (value, categoryText(value)) for value in values)
        candidates = [
            (value, normalized) for value, normalized in normalizedValues
            if (all(word in normalized for word in needle.split())
                if matchWords else not needle or needle in normalized)]
        if not preserveOrder:
            candidates.sort(key=lambda candidate: (
                not candidate[1].startswith(needle), candidate[1], candidate[0]))
        matches = tuple(value for value, _ in candidates)
        editor.configure(values=matches)
        if not showMatches: return
        try:
            editor.tk.call("ttk::combobox::Post", editor)
        except tk.TclError:
            pass
    editor.bind("<KeyRelease>", filterValues, add="+")
    return filterValues


def openComboboxPopup(editor):
    try:
        if editor.winfo_exists():
            editor.tk.call("ttk::combobox::Post", editor)
    except tk.TclError:
        pass


def bindComboboxFocusOut(editor, commit):
    def finish(event=None):
        editor.after_idle(lambda: finishPopupFocus(editor, commit))
    editor.bind("<FocusOut>", finish, add="+")
    return finish


def finishPopupFocus(editor, commit):
    try:
        if not editor.winfo_exists(): return
        popup = editor.tk.call(
            "ttk::combobox::PopdownWindow", editor)
        if editor.tk.call("wm", "state", popup) == "normal":
            return
    except tk.TclError:
        pass
    return commit()
