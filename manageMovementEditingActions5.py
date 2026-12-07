


class ManageMovementEditingMixinActions5Mixin:
    def cancelMovementCategoryEdit(self, event=None):
        if self.movementCategoryEdit is not None:
            editor = self.movementCategoryEdit[0]
            if self.movementCategoryPopup: editor.tk.call("ttk::combobox::Unpost", editor)
            editor.place_forget()
        self.movementCategoryEdit = None
        self.movementCategoryPopup = False
        return "break"

    def movementCategoryFocusIn(self, event):
        if self.movementCategoryEdit is not None and self.movementCategoryEdit[0] is event.widget:
            self.movementCategoryFocused = True

    def movementCategoryFocusOut(self, event):
        editor = event.widget
        if not self.movementCategoryFocused or self.movementCategoryEdit is None or self.movementCategoryEdit[0] is not editor: return
        session = self.movementCategoryEdit
        editor.after_idle(lambda: self.finishMovementCategoryFocus(editor, session))

    def finishMovementCategoryFocus(self, editor, session):
        if self.movementCategoryEdit is not session: return
        focused = str(self.window.tk.call("focus"))
        if focused.startswith(str(editor)): return
        if not focused and self.movementCategoryPopup:
            popup = editor.tk.call("ttk::combobox::PopdownWindow", editor)
            if editor.tk.call("wm", "state", popup) == "normal": return
        self.finishMovementCategoryEdit()
