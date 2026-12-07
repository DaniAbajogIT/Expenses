
from expenseApplication.loadExpenseSettings import ManageExpenseSettingsMixinLoadexpensesettings
from expenseApplication.saveExpenseSettings import ManageExpenseSettingsMixinSaveexpensesettings
from expenseApplication.applyExpenseSettings import ManageExpenseSettingsMixinApplyexpensesettings

class ManageExpenseSettingsMixin(ManageExpenseSettingsMixinLoadexpensesettings, ManageExpenseSettingsMixinSaveexpensesettings, ManageExpenseSettingsMixinApplyexpensesettings):
    def readGeneralFontSize(self):
        row = self.connection.execute(
            "SELECT value FROM app_settings "
            "WHERE key = 'general_font_size'").fetchone()
        try:
            return min(16, max(7, int(row[0] if row else 9)))
        except (TypeError, ValueError):
            return 9

    def applyGeneralFontSize(self, size=None):
        import tkinter as tk
        from tkinter import font
        size = self.readGeneralFontSize() if size is None else size
        self.generalFontSize = size
        for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont"):
            try:
                font.nametofont(name, root=self.window).configure(
                    size=size)
            except tk.TclError:
                pass

    def editGeneralFontSize(self):
        from tkinter import messagebox, simpledialog
        import sqlite3
        value = simpledialog.askinteger(
            "General font size",
            "Font size (7-16):",
            parent=self.window,
            initialvalue=self.generalFontSize,
            minvalue=7, maxvalue=16)
        if value is None: return
        try:
            with self.connection:
                self.connection.execute(
                    "INSERT INTO app_settings (key, value) "
                    "VALUES ('general_font_size', ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (str(value),))
        except sqlite3.Error as error:
            messagebox.showerror(
                "General font size", str(error),
                parent=self.window)
            return
        self.applyGeneralFontSize(value)
        self.refresh()
