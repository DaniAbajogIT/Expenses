import json
import sqlite3
from datetime import date
from decimal import Decimal, InvalidOperation
from tkinter import messagebox

from formatAmount import formatAmount


def validPercentage(value):
    if not isinstance(value, str): return False
    try:
        number = Decimal(value)
        return number.is_finite() and 0 <= number <= 100
    except InvalidOperation:
        return False


def validGrouping(value):
    if not isinstance(value, list) or len(value) != 2: return False
    count, unit = value
    if type(count) is not int or unit not in ("Months", "Days"): return False
    limit = 9999 * 12 if unit == "Months" else date.max.toordinal()
    return 1 <= count <= limit


def validPeriod(value):
    if not isinstance(value, list) or len(value) != 3: return False
    start, end, months = value
    if not all(isinstance(part, str) for part in value): return False
    try:
        for part in (start, end):
            if part and date.fromisoformat(part).isoformat() != part: return False
    except ValueError:
        return False
    return (not start or not end or start <= end) and (
        not months or months.isascii() and months.isdigit() and bool(months.lstrip("0")))


def validFilters(value, columns):
    if not isinstance(value, dict): return False
    for column, parts in value.items():
        if column not in columns or not isinstance(parts, list) or len(parts) != 3: return False
        selected, start, end = parts
        if selected is not None and (not isinstance(selected, list) or
                                     not all(isinstance(item, str) for item in selected)): return False
        if any(part is not None and not isinstance(part, str) for part in (start, end)): return False
        if not validPeriod([start or "", end or "", ""]): return False
    return True
from bindClassMixins import bindClassMixins
from bindViewSettings import BindViewSettingsMixin
from loadViewSettings import LoadViewSettingsMixin


class ViewSettings(BindViewSettingsMixin, LoadViewSettingsMixin):
    def __init__(self, application):
        self.application = application
        self.bindings = []
        self.tables = {}
        self.loading = False
        self.invalidSettings = set()

    def read(self, name, default, valid):
        row = self.application.connection.execute(
            "SELECT value FROM app_settings WHERE key = ?", (f"view_{name}",)).fetchone()
        if row is None: return default
        try:
            value = json.loads(row[0])
        except (TypeError, ValueError):
            value = None
            validValue = False
        else:
            validValue = valid(value)
        if not validValue:
            key = (self.application.connection, name, row[0])
            if key not in self.invalidSettings:
                self.invalidSettings.add(key)
                messagebox.showwarning("Settings",
                    f"Invalid view setting {name}; using its default.", parent=self.application.window)
            return default
        return value

    def save(self, name, value):
        return self.saveMany({name: value})

    def saveMany(self, values):
        before = self.application.connection.total_changes
        try:
            with self.application.connection:
                self.application.connection.executemany(
                    "INSERT INTO app_settings (key, value) VALUES (?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value "
                    "WHERE app_settings.value != excluded.value",
                    ((f"view_{name}", json.dumps(value, ensure_ascii=False))
                     for name, value in values.items()))
            self.application.editViewChangeCount += self.application.connection.total_changes - before
            return True
        except sqlite3.Error as error:
            messagebox.showerror("Settings", f"Cannot save view settings: {error}",
                                 parent=self.application.window)
            return False


bindClassMixins(ViewSettings, globals())








def initializeViewSettings(app):
    settings = ViewSettings(app)
    app.viewSettings = settings
    boolean = lambda value: type(value) is bool
    settings.bind("expenseMode", app.expenseCategoryChart.mode,
                  lambda value: value in (
                      "stacked", "columns", "cheese"))
    settings.bind("expenseFixedOrder", app.expenseCategoryChart.fixedCategoryOrder, boolean)
    settings.bind("expenseGroupSmall", app.expenseCategoryChart.groupSmall, boolean)
    settings.bind("expenseShowBudget", app.expenseCategoryChart.showBudget, boolean)
    settings.bind("projectStacked", app.projectChart.stacked, boolean)
    settings.bind("projectCompactX", app.projectChart.compactX, boolean)
    settings.bind("projectGroupSmall", app.projectChart.groupSmall, boolean)
    settings.bind("projectPercentage", app.projectChart.groupPercentage, validPercentage)
    settings.bind("projectShowFinished", app.projectChart.showFinished, boolean)
    settings.bind("showAccepted", app.showAccepted, boolean)
    settings.bind("dynamicCategories", app.monthlyTable.showCategories, boolean)
    settings.bind("dynamicRows", app.monthlyTable.monthsInRows, boolean)
    settings.bindDynamic(app.monthlyTable)
    for name, chart in app.catalogCharts.items():
        settings.bind(f"{name}Stacked", chart.stacked, boolean)
        settings.bind(f"{name}GroupSmall", chart.groupSmall, boolean)
        chart.saveViewPercentage = lambda value, name=name: settings.save(f"{name}Percentage", str(value))
    app.expenseCategoryChart.saveViewPercentage = lambda value: settings.save("expensePercentage", str(value))
    app.expenseCategoryChart.saveViewAxis = lambda value: settings.save("expenseAxisMaximum", value)
    app.monthlyTable.saveViewGrouping = lambda count, unit: settings.save("dynamicGrouping", [count, unit])
    for name, tableFilter, sort in (
            ("movements", app.tableFilter, True),
            ("duplicates", app.duplicatesTable.tableFilter, True),
            ("concepts", app.conceptsFilter, True),
            ("categories", app.availableConceptsFilter, False),
            ("projects", app.projectBudgets.tableFilter, False),
            ("tickets", app.ticketsView.tableFilter, True),
            ("products", app.productsView.tableFilter, True),
            ("suppliers", app.suppliersView.tableFilter, True)):
        settings.bindTable(name, tableFilter, sort)
    for projectId, (_, view) in getattr(app, "projectMaterialTabs", {}).items():
        settings.bindMaterial(projectId, view)
    settings.load()
