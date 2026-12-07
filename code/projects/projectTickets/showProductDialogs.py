import tkinter as tk
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from tkinter import ttk

from configureToolWindow import configureToolWindow
from createResponsiveToolbar import createResponsiveToolbar
from formatAmount import formatAmount
from parseBankAmount import parseBankAmount
from projectTickets.scheduleProductDialog import scheduleProductDialogGrab






from projectTickets.showProductDecisions import (
    showNewProductDecision,
    showTicketAmountDecision)

def calculateImpactTotal(units, price):
    try:
        quantity = Decimal(str(units).replace(",", "."))
    except InvalidOperation:
        return 0
    if not quantity.is_finite() or quantity < 0: return 0
    return int(
        (quantity * Decimal(price)).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP))


def usageAmountTag(ticketTotal, movementTotal, movementId):
    if movementId is None or ticketTotal == movementTotal:
        return ()
    return (
        ("amountOver",)
        if ticketTotal > movementTotal
        else ("amountRemaining",))


def movementAmountTag(ticketTotal, movementTotal, ticketId):
    if ticketId is None: return ()
    if ticketTotal == movementTotal: return ("movementExact",)
    return (
        ("movementOver",)
        if ticketTotal > movementTotal
        else ("movementRemaining",))


def buildProductImpactTable(
        frame, values, usage, materialUsage=()):
    ttk.Label(
        frame,
        text="Final linked values after Update all lines:").grid(
            row=2, column=0, sticky="w", pady=(0, 4))
    table = ttk.Treeview(
        frame, columns=(
            "type", "date", "ticket", "product", "units", "unit",
            "price", "total", "supplier", "project", "material", "budgetMode"),
        show="headings")
    for column, title, width in (
            ("type", "Type", 80),
            ("date", "Date", 90), ("ticket", "Ticket", 190),
            ("product", "Product", 190), ("units", "Units", 65),
            ("unit", "Unit", 80), ("price", "Price / unit", 145),
            ("total", "Total", 145), ("supplier", "Supplier", 140),
            ("project", "Project", 140), ("material", "Material", 140),
            ("budgetMode", "Budget", 90)):
        table.heading(column, text=title)
        table.column(column, width=width)
    table.grid(row=3, column=0, sticky="nsew")
    scrollbar = ttk.Scrollbar(
        frame, orient="vertical", command=table.yview)
    scrollbar.grid(row=3, column=1, sticky="ns")
    horizontal = ttk.Scrollbar(
        frame, orient="horizontal", command=table.xview)
    horizontal.grid(row=4, column=0, sticky="ew")
    table.configure(
        yscrollcommand=scrollbar.set,
        xscrollcommand=horizontal.set)
    newPrice = abs(parseBankAmount(values["unitPrice"] or "0"))
    for _, date, ticket, concept, units, price, total, project, material, \
            magnitude, supplier, ticketTotal, movementTotal, movementId \
            in usage:
        table.insert(
            "", "end", values=(
                "Ticket", date, ticket, values["concept"], units,
                values["magnitude"] or "units",
                formatAmount(newPrice),
                formatAmount(calculateImpactTotal(units, newPrice)),
                values["supplier"] or "No supplier",
                project or "", material or "", "Ticket item"),
            tags=usageAmountTag(
                ticketTotal, movementTotal, movementId))
    for _, project, material, units, _, budget, automatic, \
            _, _ in materialUsage:
        proposed = (
            calculateImpactTotal(units, newPrice)
            if automatic == 2 else budget)
        table.insert(
            "", "end", values=(
                "Material", "", "", values["concept"], units,
                values["magnitude"] or "units",
                formatAmount(newPrice), formatAmount(proposed),
                values["supplier"] or "No supplier",
                project, material,
                "Automatic" if automatic == 2 else "Manual"))
    table.tag_configure("amountOver", background="#fde8e7")
    table.tag_configure("amountRemaining", background="#e7f6ea")
    return table


def showProductEditImpactDecision(
        parent, product, values, usage, materialUsage=()):
    choice = tk.StringVar(value="cancel")
    window = tk.Toplevel(parent)
    parent.update_idletasks()
    configureToolWindow(
        window, "Edit product and affected linked lines", "1100x650")
    window.minsize(720, 440)
    window.transient(parent.winfo_toplevel())
    frame = ttk.Frame(window, padding=12)
    frame.pack(fill="both", expand=True)
    ttk.Label(
        frame,
        text=(
            f'Edit "{product.name}". '
            f"{len(usage)} linked ticket item(s) and "
            f"{len(materialUsage)} material line(s) will be affected "
            "if you update all lines."),
        wraplength=900).pack(
            fill="x", pady=(0, 8))
    changes = ttk.Frame(frame)
    changeValues = (
        ("Product", product.name, values["concept"]),
        ("Unit", product.magnitude, values["magnitude"]),
        ("Price / unit", formatAmount(product.unitPriceCents),
         formatAmount(abs(parseBankAmount(
             values["unitPrice"] or "0")))),
        ("Supplier", product.supplier or "No supplier",
         values["supplier"] or "No supplier"))
    for column, (field, current, proposed) in enumerate(changeValues):
        changes.columnconfigure(column, weight=1)
        ttk.Label(
            changes, text=field, relief="groove",
            anchor="center").grid(
                row=0, column=column, sticky="ew")
        changed = str(current) != str(proposed)
        ttk.Label(
            changes,
            text=(f"{current} → {proposed}"
                  if changed else str(proposed)),
            relief="groove", anchor="center",
            foreground="#b42318" if changed else "").grid(
                row=1, column=column, sticky="ew")
    changes.pack(fill="x", pady=(0, 10))
    impact = ttk.Frame(frame)
    impact.pack(fill="both", expand=True)
    impact.columnconfigure(0, weight=1)
    impact.rowconfigure(3, weight=1)
    buildProductImpactTable(
        impact, values, usage, materialUsage)
    actions = ttk.Frame(frame)
    actions.pack(fill="x", pady=(10, 0))
    def choose(value):
        choice.set(value)
        try: window.grab_release()
        except tk.TclError: pass
        window.destroy()
    ttk.Button(
        actions, text="Cancel",
        command=lambda: choose("cancel")).pack(side="right")
    ttk.Button(
        actions, text="Create another product",
        command=lambda: choose("new")).pack(
            side="right", padx=(0, 8))
    ttk.Button(
        actions, text="Edit product only",
        command=lambda: choose("edit")).pack(
            side="right", padx=(0, 8))
    ttk.Button(
        actions, text="Update all lines",
        command=lambda: choose("update")).pack(
            side="right", padx=(0, 8))
    window.protocol("WM_DELETE_WINDOW", lambda: choose("cancel"))
    window.bind("<Escape>", lambda event: choose("cancel"))
    scheduleProductDialogGrab(window)
    window.wait_window()
    return choice.get()
