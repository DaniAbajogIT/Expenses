import tkinter as tk
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from tkinter import ttk

from configureToolWindow import configureToolWindow
from createResponsiveToolbar import createResponsiveToolbar
from formatAmount import formatAmount
from parseBankAmount import parseBankAmount


from projectTickets.showProductDialogs import (
    showNewProductDecision,
    showTicketAmountDecision,
    calculateImpactTotal,
    usageAmountTag,
    movementAmountTag,
    buildProductImpactTable,
    showProductEditImpactDecision)

def scheduleDialogGrab(window):
    schedule = None
    def grab():
        nonlocal schedule
        schedule = None
        if not window.winfo_exists(): return
        try: window.grab_set()
        except tk.TclError: pass
    def cancel(event):
        nonlocal schedule
        if event.widget is window and schedule is not None:
            window.after_cancel(schedule)
            schedule = None
    schedule = window.after_idle(grab)
    window.bind("<Destroy>", cancel, add="+")
















def showMovementTicketChooser(
        parent, connection, assignTicketId, selectMovement):
    ticketName, assignTotal, movements = loadMovementTicketChoices(
        connection, assignTicketId)
    window = tk.Toplevel(parent)
    configureToolWindow(
        window,
        ("Assign movement to ticket"
         if assignTicketId is not None
         else "Choose movement for ticket"),
        "1050x650")
    frame = ttk.Frame(window, padding=10)
    frame.pack(fill="both", expand=True)
    if ticketName is not None:
        ttk.Label(
            frame, text=f"Ticket: {ticketName} (ID {assignTicketId})",
            wraplength=1000).pack(anchor="w", pady=(0, 6))
    controls = buildMovementChooserControls(
        frame, len(movements), assignTicketId)
    table = buildMovementChooserTable(
        frame, movements, assignTotal)
    actions = ttk.Frame(frame)
    actions.pack(fill="x", pady=(8, 0))
    ttk.Button(
        actions, text="Cancel", command=window.destroy).pack(
            side="right")
    ttk.Button(
        actions,
        text=("Assign selected movement"
              if assignTicketId is not None
              else "Add or open ticket"),
        command=lambda: selectMovement(
            table, window, assignTicketId)).pack(
                side="right", padx=(0, 8))
    table.bind(
        "<Double-1>",
        lambda event: selectMovement(
            table, window, assignTicketId))
    window.protocol("WM_DELETE_WINDOW", window.destroy)
    scheduleDialogGrab(window)
    return window, table


def loadMovementTicketChoices(connection, assignTicketId):
    assignTotal = None
    ticketName = None
    if assignTicketId is not None:
        ticket = connection.execute(
            "SELECT t.name, COALESCE(SUM(mi.totalCents), 0) "
            "FROM tickets t LEFT JOIN movement_items mi ON mi.ticketId = t.id "
            "WHERE t.id = ? GROUP BY t.id", (assignTicketId,)).fetchone()
        if ticket is None: raise ValueError("The ticket no longer exists.")
        ticketName, assignTotal = ticket
    expenseFilter = "WHERE lower(trim(m.type)) IN ('gasto', 'expense') " if assignTicketId is not None else ""
    movements = connection.execute(
        "SELECT m.id, m.date, m.type, m.description, "
        "m.cents, m.account, t.name, t.id, "
        "COALESCE((SELECT SUM(mi.totalCents) "
        "FROM movement_items mi WHERE mi.ticketId = t.id), 0) "
        "FROM movements m LEFT JOIN tickets t "
        "ON t.movementId = m.id "
        f"{expenseFilter}ORDER BY m.date DESC, m.id DESC").fetchall()
    return ticketName, assignTotal, movements


def buildMovementChooserControls(frame, movementCount, assignTicketId):
    controls = createResponsiveToolbar(frame, pady=(0, 6))
    summary = tk.StringVar(value=(
        f"Movements: {movementCount}  | "
        + ("Select one to assign to the current ticket"
           if assignTicketId is not None
           else "Select one to add or open its ticket")))
    ttk.Label(controls, textvariable=summary).pack(side="left")
    return controls


def buildMovementChooserTable(frame, movements, assignTotal):
    tableFrame = ttk.Frame(frame)
    tableFrame.pack(fill="both", expand=True)
    table = ttk.Treeview(
        tableFrame, columns=(
            "date", "type", "description", "amount",
            "account", "ticket"),
        show="headings", selectmode="browse")
    for column, title, width in (
            ("date", "Date", 100), ("type", "Type", 80),
            ("description", "Description", 390),
            ("amount", "Amount", 110),
            ("account", "Account", 180),
            ("ticket", "Ticket", 180)):
        table.heading(column, text=title)
        table.column(
            column, width=width,
            anchor="e" if column == "amount" else "w")
    vertical = ttk.Scrollbar(
        tableFrame, orient="vertical", command=table.yview)
    horizontal = ttk.Scrollbar(
        tableFrame, orient="horizontal", command=table.xview)
    table.configure(
        yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
    table.grid(row=0, column=0, sticky="nsew")
    vertical.grid(row=0, column=1, sticky="ns")
    horizontal.grid(row=1, column=0, sticky="ew")
    tableFrame.rowconfigure(0, weight=1)
    tableFrame.columnconfigure(0, weight=1)
    for identifier, date, movementType, description, cents, account, \
            ticket, ticketId, itemTotal in movements:
        tags = (
            ("movementOver",) if assignTotal > abs(cents or 0) else ()
        ) if assignTotal is not None else movementAmountTag(
            itemTotal, abs(cents or 0), ticketId)
        table.insert(
            "", "end", iid=str(identifier),
            values=(date, movementType, description,
                    formatAmount(cents), account,
                    ticket or "Add ticket"),
            tags=tags)
    table.tag_configure(
        "movementExact", foreground="#15803d")
    table.tag_configure(
        "movementOver", foreground="#b42318")
    table.tag_configure(
        "movementRemaining", foreground="#222222")
    return table
