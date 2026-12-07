from tkinter import ttk

from filterTable import TableFilter, stripeRows
from formatAmount import formatAmount
from saveMovement import movementLabels
from showConceptRules import conceptWithoutReference


def createDuplicateTable(parent):
    frame = ttk.Frame(parent)
    table = ttk.Treeview(frame, columns=("group", "origin", "match", "date", "type", "description", "category", "account", "amount", "accepted"), show="headings", selectmode="extended")
    stripeRows(table)
    table.tag_configure("unaccepted", background="#fbe1e1")
    table.tag_configure("accepted", background="#ddf3dd")
    table.tableFilter = TableFilter(parent, table)
    frame.pack(fill="both", expand=True)
    for column, title, width in (("group", "Group", 60), ("origin", "Source", 135), ("match", "Matches", 135), ("date", "Date", 100), ("type", "Type", 90),
                                 ("description", "Description", 220), ("category", "Category", 120), ("account", "Account", 120), ("amount", "Amount", 100),
                                 ("accepted", "Accepted", 80)):
        table.heading(column, text=title)
        table.column(column, width=width, minwidth=60)
    table.configure(displaycolumns=("group", "origin", "match", "date", "type", "description",
                                    "category", "amount", "accepted"))
    vertical = ttk.Scrollbar(frame, orient="vertical", command=table.yview)
    horizontal = ttk.Scrollbar(frame, orient="horizontal", command=table.xview)
    table.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
    table.grid(row=0, column=0, sticky="nsew")
    vertical.grid(row=0, column=1, sticky="ns")
    horizontal.grid(row=1, column=0, sticky="ew")
    frame.rowconfigure(0, weight=1)
    frame.columnconfigure(0, weight=1)
    return table


def showDuplicateGroups(table, groups, accepted=None, showAccepted=False, categories=None,
                        descending=True, movementConcepts=None):
    accepted = accepted or set()
    categories = categories or {}
    movementConcepts = movementConcepts or {}
    table.tableFilter.clear()
    number = 0
    rows = []
    for group in groups:
        reference = min(group, key=lambda movement: movement[0])
        candidates = [movement for movement in group if movement != reference and (showAccepted or movement[0] not in accepted)]
        if not candidates: continue
        number += 1
        match = f"Database #{reference[0]}"
        for identifier, movementDate, movementType, description, cents, account in candidates:
            label = f"Database #{identifier}"
            isAccepted = identifier in accepted
            concept = movementConcepts.get(identifier, description)
            concept = conceptWithoutReference(concept)
            if concept != description:
                concept = f"{concept} (Original: {description})"
            categoryKey = movementConcepts.get(identifier, description)
            category = (
                categories.get(categoryKey, "")
                if categoryKey != description
                else categories.get(description, ""))
            values = (number, label, match, movementDate, movementLabels.get(movementType, movementType),
                      concept, category,
                      account, formatAmount(cents),
                      "Yes" if isAccepted else "No")
            rows.append((isAccepted, identifier, values))
    rows.sort(key=lambda row: row[0])
    rows.sort(key=lambda row: row[2][3], reverse=descending)
    for isAccepted, identifier, values in rows:
        table.insert("", "end", iid=f"local:{identifier}", values=values, tags=("accepted" if isAccepted else "unaccepted",))
    table.tableFilter.load()
    return number
