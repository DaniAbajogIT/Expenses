from tkinter import ttk


projectOrderChoices = ("OrderByTime", "OrderByStatus")
materialOrderNames = {"OrderByTime": "ByTime", "OrderByStatus": "ByStatus"}


def createProjectOrderChoice(parent, onSelect, descending=False):
    values = projectOrderChoices + (("OrderByProgressDescending",) if descending else ())
    choice = ttk.Combobox(parent, values=values, state="readonly", width=25)
    choice.pack(side="left", padx=(12, 0))
    choice.bind("<<ComboboxSelected>>", onSelect)
    return choice
