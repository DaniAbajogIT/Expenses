from filterCategoryPopup import bindCategoryPopup


def bindSearchPopup(editor, getValues, preserveOrder=False, matchWords=False):
    popup = editor.tk.call("ttk::combobox::PopdownWindow", editor)
    listbox = f"{popup}.f.l"
    editor.tk.call("bind", listbox, "<Map>", "break")
    bindCategoryPopup(editor, getValues, preserveOrder=preserveOrder, matchWords=matchWords)

    def selectSuggestion(event):
        if not editor.cget("values"): return "break"
        editor.tk.call("ttk::combobox::Post", editor)
        editor.tk.call("focus", listbox)
        return "break"

    editor.bind("<Down>", selectSuggestion)
