import tkinter as tk
from configureToolWindow import configureToolWindow
from tkinter import messagebox, ttk


def selectColumns(owner):
    columns = owner.table["columns"]
    if not columns:
        messagebox.showinfo("Columns", "There are no columns to select.", parent=owner.table)
        return
    revision = owner.revision
    displayed = owner.table["displaycolumns"]
    visible = columns if displayed == ("#all",) else displayed
    window = tk.Toplevel(owner.table)
    configureToolWindow(window, "Select columns", "760x500")
    window.transient(owner.table.winfo_toplevel())
    frame = ttk.Frame(window, padding=8)
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text="Use Ctrl or Shift to select columns.").pack(anchor="w")
    listFrame = ttk.Frame(frame)
    listFrame.pack(fill="both", expand=True, pady=6)
    choices = tk.Listbox(listFrame, selectmode="extended", exportselection=False)
    scrollbar = ttk.Scrollbar(listFrame, orient="vertical", command=choices.yview)
    choices.configure(yscrollcommand=scrollbar.set)
    choices.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")
    for index, column in enumerate(columns):
        choices.insert("end", owner.titles[column])
        if column in visible: choices.selection_set(index)

    def apply():
        if owner.revision != revision:
            messagebox.showerror("Table changed", "The table has changed. Close and reopen the column selector.", parent=window)
            return
        selected = tuple(columns[index] for index in choices.curselection())
        if not selected:
            messagebox.showerror("Select columns", "Select at least one column.", parent=window)
            return
        if hasattr(owner, "saveViewColumns") and not owner.saveViewColumns(selected):
            return
        owner.table.configure(displaycolumns=selected)
        owner.fitted = False
        owner.fitWhenMapped()
        window.destroy()

    buttons = ttk.Frame(frame)
    buttons.pack(fill="x", pady=(8, 0))
    ttk.Button(buttons, text="Apply", command=apply).pack(side="left")
    ttk.Button(buttons, text="Cancel", command=window.destroy).pack(side="left", padx=6)
    ttk.Button(buttons, text="Select all", command=lambda: choices.selection_set(0, "end")).pack(side="right")
