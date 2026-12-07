import tkinter as tk
from configureToolWindow import configureToolWindow
from tkinter import ttk

from parseMovement import findZeroType, parseMovement


class InvalidRowView:
    def __init__(
            self, parent, row, titles, values, error,
            invalidNumber=1, invalidTotal=1):
        self.window = tk.Toplevel(parent)
        configureToolWindow(
            self.window,
            f"Invalid {invalidNumber} of {invalidTotal} · row {row[0]}",
            "850x600")
        self.window.transient(parent)
        self.window.protocol("WM_DELETE_WINDOW", self.cancel)
        self.result = ("cancel", None, None)
        self.rowNumber = row[0]
        frame = ttk.Frame(self.window, padding=10)
        frame.pack(fill="both", expand=True)
        remaining = max(0, invalidTotal - invalidNumber)
        ttk.Label(
            frame,
            text=(
                f"Invalid {invalidNumber} of {invalidTotal}"
                f"  |  {remaining} remaining  |  Source row {row[0]}"),
            font=("TkDefaultFont", 9, "bold")).pack(
                anchor="w", pady=(0, 8))
        self.error = tk.StringVar(value=str(error))
        ttk.Label(frame, textvariable=self.error, wraplength=700, foreground="red").pack(anchor="w", pady=(0, 8))
        ttk.Label(frame, text=f"Original row {row[0]}:").pack(anchor="w")
        details = ttk.Frame(frame)
        details.pack(fill="both", expand=True)
        text = tk.Text(details, height=8, wrap="none")
        vertical = ttk.Scrollbar(details, orient="vertical", command=text.yview)
        horizontal = ttk.Scrollbar(details, orient="horizontal", command=text.xview)
        text.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        text.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        details.columnconfigure(0, weight=1)
        details.rowconfigure(0, weight=1)
        for index, value in enumerate(values):
            title = titles[index] if index < len(titles) else f"Column {index + 1}"
            text.insert("end", f"{title}: {value}\n")
        text.configure(state="disabled")
        form = ttk.LabelFrame(frame, text="Data to import", padding=8)
        form.pack(fill="x", pady=8)
        self.fields = []
        for index, (title, value) in enumerate(zip(("Date", "Description", "Amount", "Account"), row[1:])):
            ttk.Label(form, text=title).grid(row=index, column=0, sticky="w")
            field = ttk.Entry(form)
            field.insert(0, str(value))
            field.grid(row=index, column=1, sticky="ew", padx=(8, 0), pady=2)
            self.fields.append(field)
        self.zeroType = findZeroType(titles, values)
        form.columnconfigure(1, weight=1)
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Cancel import", command=self.cancel).pack(side="left")
        ttk.Button(buttons, text="Skip row", command=self.skip).pack(side="left", padx=8)
        ttk.Button(buttons, text="Accept row", command=self.accept).pack(side="right")

    def accept(self):
        row = (self.rowNumber, *(field.get() for field in self.fields))
        if not row[3].strip():
            self.skip()
            return
        zeroType = self.zeroType
        try:
            parseMovement(row, zeroType)
        except ValueError as error:
            self.error.set(str(error))
            return
        self.result = ("accept", row, zeroType)
        self.window.destroy()

    def skip(self):
        self.result = ("skip", None, None)
        self.window.destroy()

    def cancel(self):
        self.window.destroy()


def showInvalidRow(
        parent, row, titles, values, error,
        invalidNumber=1, invalidTotal=1):
    view = InvalidRowView(
        parent, row, titles, values, error,
        invalidNumber, invalidTotal)
    previous = view.window.grab_current()
    view.window.grab_set()
    try:
        view.window.wait_window()
    finally:
        if previous is not None and previous.winfo_exists(): previous.grab_set()
    return view.result
