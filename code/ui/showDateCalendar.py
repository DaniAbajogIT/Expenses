import calendar
import tkinter as tk
from datetime import date
from tkinter import ttk


def showDateCalendar(parent, value, openLabel="Never"):
    try: selected = date.fromisoformat(value.get())
    except ValueError: selected = date.today()
    window = tk.Toplevel(parent)
    window.title("Choose date")
    window.transient(parent)
    window.resizable(False, False)
    frame = ttk.Frame(window, padding=10)
    frame.pack(fill="both", expand=True)
    header = ttk.Frame(frame)
    header.grid(row=0, column=0, columnspan=7, sticky="ew")
    monthLabel = ttk.Label(header, anchor="center")
    monthLabel.pack(side="left", expand=True, fill="x")
    days = ttk.Frame(frame)
    days.grid(row=1, column=0, columnspan=7, pady=5)
    current = [selected.year, selected.month]

    def choose(day):
        value.set(day.isoformat())
        window.destroy()

    def draw():
        for child in days.winfo_children(): child.destroy()
        year, month = current
        monthLabel.configure(text=date(year, month, 1).strftime("%B %Y"))
        for column, dayName in enumerate(calendar.day_abbr):
            ttk.Label(days, text=dayName, anchor="center", width=4).grid(row=0, column=column)
        for row, week in enumerate(calendar.Calendar().monthdayscalendar(year, month), 1):
            for column, day in enumerate(week):
                if day:
                    ttk.Button(days, text=str(day), width=4,
                               command=lambda day=day: choose(date(year, month, day))).grid(row=row, column=column)

    def move(offset):
        index = (current[0] - 1) * 12 + current[1] - 1 + offset
        if 0 <= index < 9999 * 12:
            current[:] = [index // 12 + 1, index % 12 + 1]
            draw()

    ttk.Button(header, text="<", width=3, command=lambda: move(-1)).pack(side="left", before=monthLabel)
    ttk.Button(header, text=">", width=3, command=lambda: move(1)).pack(side="right")
    footer = ttk.Frame(frame)
    footer.grid(row=2, column=0, columnspan=7, sticky="ew")
    ttk.Button(footer, text="Today", command=lambda: choose(date.today())).pack(side="left")
    ttk.Button(
        footer, text=openLabel,
        command=lambda: (
            value.set(openLabel), window.destroy())).pack(
                side="right")
    window.bind("<Escape>", lambda event: window.destroy())
    draw()
    return window
