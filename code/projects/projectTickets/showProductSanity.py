import tkinter as tk
from tkinter import ttk

from configureToolWindow import configureToolWindow
from createResponsiveToolbar import createResponsiveToolbar
from formatAmount import formatAmount
from projectTickets.checkProductSanity import (
    findProductInconsistencies)


class ProductSanityView:
    def __init__(self, parent, connection):
        self.connection = connection
        self.window = tk.Toplevel(parent)
        configureToolWindow(
            self.window, "Product consistency check", "1280x650")
        self.window.minsize(1050, 520)
        self.window.transient(parent)
        frame = ttk.Frame(self.window, padding=10)
        frame.pack(fill="both", expand=True)
        controls = createResponsiveToolbar(frame, pady=(0, 6))
        ttk.Button(
            controls, text="Refresh",
            command=self.refresh).pack(side="left")
        ttk.Button(
            controls, text="Close",
            command=self.window.destroy).pack(
                side="left", padx=(6, 0))
        self.summary = tk.StringVar()
        ttk.Label(
            controls, textvariable=self.summary).pack(
                side="left", padx=(12, 0))
        self.table = ttk.Treeview(
            frame, columns=(
                "date", "ticket", "product", "field",
                "current", "expected"),
            show="headings")
        for column, title, width in (
                ("date", "Date", 100),
                ("ticket", "Ticket", 240),
                ("product", "Product", 240),
                ("field", "Field", 140),
                ("current", "Current value", 220),
                ("expected", "Expected product", 220)):
            self.table.heading(column, text=title)
            self.table.column(column, width=width)
        self.table.pack(fill="both", expand=True)
        self.refresh()

    def refresh(self):
        for item in self.table.get_children():
            self.table.delete(item)
        issues = findProductInconsistencies(self.connection)
        for issue in issues:
            date, ticket, product, field, current, expected = issue
            if field == "Price / unit":
                current = formatAmount(int(current))
                expected = formatAmount(int(expected))
            self.table.insert(
                "", "end", values=(
                    date, ticket, product, field, current, expected))
        self.summary.set(
            " | Product data is consistent"
            if not issues
            else f" | Inconsistencies: {len(issues)}")
