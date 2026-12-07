import tkinter as tk
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from tkinter import ttk

from configureToolWindow import configureToolWindow
from createResponsiveToolbar import createResponsiveToolbar
from formatAmount import formatAmount
from parseBankAmount import parseBankAmount
from projectTickets.scheduleProductDialog import scheduleProductDialogGrab


def showNewProductDecision(parent, name):
    choice = tk.BooleanVar(master=parent, value=False)
    owner = parent.winfo_toplevel()
    window = tk.Frame(owner, highlightthickness=1, highlightbackground="#777777")
    frame = ttk.Frame(window, padding=16)
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text="Create product", font=("TkDefaultFont", 10, "bold")).pack(anchor="w", pady=(0, 8))
    wraplength = min(480, max(1, owner.winfo_width() - 60)) if owner.winfo_width() > 1 else 480
    ttk.Label(
        frame, text=f'No product named "{name}" exists in Products.',
        foreground="#b42318", wraplength=wraplength).pack(anchor="w")
    ttk.Label(frame, text="Add it to Products?").pack(anchor="w", pady=(8, 12))
    actions = ttk.Frame(frame)
    actions.pack(fill="x")
    def choose(value):
        choice.set(value)
        window.destroy()
    no = ttk.Button(actions, text="No", command=lambda: choose(False))
    no.pack(side="right")
    yes = ttk.Button(actions, text="Yes", command=lambda: choose(True))
    yes.pack(side="right", padx=(0, 8))
    for widget in (window, no, yes):
        widget.bind("<Escape>", lambda event: choose(False))
        widget.bind("<Return>", lambda event: choose(True))
    window.place(relx=0.5, rely=0.5, anchor="center")
    window.lift()
    scheduleProductDialogGrab(window)
    yes.focus_set()
    window.wait_window()
    return choice.get()


def showTicketAmountDecision(parent, name, requested, movement, units):
    choice = tk.StringVar(master=parent, value="cancel")
    window = tk.Toplevel(parent)
    configureToolWindow(window, "Ticket exceeds movement", "500x190")
    window.minsize(480, 160)
    window.transient(parent.winfo_toplevel())
    frame = ttk.Frame(window, padding=16)
    frame.pack(fill="both", expand=True)
    ttk.Label(
        frame, text=(f'Ticket total {formatAmount(requested)} exceeds the movement '
                     f'amount {formatAmount(movement)}.\n'
                     f'Adjust the quantity of "{name}" to {units}, or unassign the movement.'),
        wraplength=460).pack(anchor="w", pady=(0, 14))
    actions = ttk.Frame(frame)
    actions.pack(fill="x")
    def choose(value):
        choice.set(value)
        window.destroy()
    adjust = ttk.Button(actions, text="Adjust quantity", command=lambda: choose("adjust"))
    adjust.pack(side="left")
    ttk.Button(actions, text="Unassign movement", command=lambda: choose("unassign")).pack(side="left", padx=8)
    ttk.Button(actions, text="Cancel", command=lambda: choose("cancel")).pack(side="left")
    window.protocol("WM_DELETE_WINDOW", lambda: choose("cancel"))
    window.bind("<Escape>", lambda event: choose("cancel"))
    window.bind("<Return>", lambda event: choose("adjust"))
    scheduleProductDialogGrab(window)
    adjust.focus_set()
    window.wait_window()
    return choice.get()
