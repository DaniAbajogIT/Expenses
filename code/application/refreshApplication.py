from datetime import date

from calculateSummary import calculateSummary
from findDuplicateGroups import findDuplicateGroups
from formatAmount import formatAmount
from loadApplicationState import filterMovementPeriod, loadApplicationState
from manageEditHistory import recordEditHistory
from renderApplication import renderMovementTableAction
from showDuplicates import showDuplicateGroups
from showMonthlySummary import monthlyTotals


def finishRefreshEditors(application):
    if not application.finishCategoryBudget(): return False
    if not application.finishCategoryType(): return False
    if not application.finishMovementAmountEdit(refresh=False): return False
    if not application.finishCategoryEdit(): return False
    if (application.conceptTextEdit is not None
            and not application.finishConceptTextEdit(refresh=False)):
        return False
    if not application.finishMovementCategoryEdit(): return False
    if not application.finishMovementConceptEdit(refresh=False): return False
    application.movementCategoryCell = None
    return application.finishNewCategory()


def finishAllEditors(application):
    if not finishRefreshEditors(application): return False
    views = [getattr(application, name, None) for name in (
        "projectBudgets", "productsView", "suppliersView",
        "ticketsView")]
    views.extend(
        view for _, view in getattr(
            application, "projectMaterialTabs", {}).values())
    for view in views:
        if view is None: continue
        finish = getattr(
            view, "finishItemEdit",
            getattr(view, "finishEdit", None))
        if finish is not None and not finish():
            return False
    return True


def loadRefreshSnapshot(application):
    state = loadApplicationState(application.connection)
    application.allMovements = state["movements"]
    application.movementOriginals = {
        movement[0]: movement[3]
        for movement in state["movements"]}
    start, end = application.allMovementDateRange()
    monthCount = 0
    if start and end:
        startDate = date.fromisoformat(start)
        endDate = date.fromisoformat(end)
        monthCount = (
            (endDate.year - startDate.year) * 12
            + endDate.month - startDate.month + 1)
    application.databaseDateRange.set(
        f"Database: {start or '—'} to {end or '—'}"
        f" | Months: {monthCount}")
    application.movementConcepts = state["movementConcepts"]
    application.splitMovementIds = state["splitMovementIds"]
    application.splitOriginalConcepts = state["splitOriginalConcepts"]
    application.incomeCorrectionTargets = state[
        "incomeCorrectionTargets"]
    application.incomeCorrectionSources = state[
        "incomeCorrectionSources"]
    application.categories = state["categories"]
    application.movementsByDescription = state["movementsByDescription"]
    application.movementsById = state["movementsById"]
    activeTab = application.tabs.select()
    refreshVisibleWorkspace(application, activeTab)
    for projectId, (chart, _) in list(getattr(
            application, "projectChartTabs", {}).items()):
        name = application.connection.execute(
            "SELECT name FROM projects WHERE id = ?",
            (projectId,)).fetchone()
        if name is None:
            application.closeProjectMaterial(projectId)
            continue
        tabName = application.projectTabName(
            projectId, name[0])
        application.monthlyTabs.tab(
            chart, text=tabName)
        application.chartHeader.schedule()
        chart.refresh()
    if hasattr(application, "projectMaterialTabs"):
        for projectId, (frame, view) in list(
                application.projectMaterialTabs.items()):
            name = application.connection.execute(
                "SELECT name FROM projects WHERE id = ?",
                (projectId,)).fetchone()
            if name is None:
                application.closeProjectMaterial(projectId)
                continue
            application.tabs.tab(
                frame, text=application.projectTabName(
                    projectId, name[0]))
            view.refresh()
    application.restoreOpenProjectTabs()
    return state


def refreshVisibleWorkspace(application, activeTab):
    activeViews = {
        str(application.projectsFrame):
            application.projectBudgets,
        str(application.ticketsFrame):
            application.ticketsView,
        str(application.productsFrame):
            application.productsView,
        str(application.suppliersFrame):
            application.suppliersView,
    }
    view = activeViews.get(activeTab)
    if view is not None:
        if activeTab in (
                str(application.productsFrame),
                str(application.suppliersFrame)):
            view.refresh(preserveOrder=True)
        else:
            view.refresh()
    activeChart = application.monthlyTabs.select()
    if activeChart == str(application.projectChart):
        application.projectChart.refresh()
    for frame, view, chart in application.catalogChartViews:
        if activeChart == str(chart): chart.refresh()


def prepareRefreshPeriod(application, state):
    movements, invalidDates = filterMovementPeriod(
        state["movements"], *application.period)
    application.periodInvalidDates = invalidDates
    if not application.activeDateDescending: movements.reverse()
    application.movements = movements
    application.reportedMovements = application.reportMovements(movements)
    refundSetting = application.cardRefundsOffsetExpenses.get()
    income, expenses, _, _ = calculateSummary(
        movements, refundSetting)
    application.periodProfit = income - expenses
    application.totalAvailable = calculateSummary(
        state["movements"], refundSetting)[3]
    return invalidDates, refundSetting


def renderRefreshCharts(
        application, state, invalidDates, refundSetting):
    try:
        if invalidDates:
            raise ValueError(
                f"Movement #{invalidDates[0]} has an invalid date "
                "and cannot be filtered.")
        rows = monthlyTotals(
            application.reportedMovements, refundSetting,
            application.monthStartDay)
        application.monthlyChart.setRows(rows)
    except ValueError as error:
        application.monthlyChart.setRows(
            [], error=f"Cannot show chart: {error}")
    application.loadAvailableConcepts()
    application.updateExpenseCategories(
        application.reportedMovements)
    adjustment = state["adjustment"]
    if (application.adjustmentConnection is not application.connection
            or application.loadedAdjustment is None
            or application.adjustmentValue.get()
            == formatAmount(application.loadedAdjustment)):
        application.adjustmentValue.set(formatAmount(adjustment))
        application.loadedAdjustment = adjustment
        application.adjustmentConnection = application.connection


def renderRefreshTables(application, state):
    accepted = state["acceptedDuplicates"]
    if not application.movementScopeActive:
        renderMovementTableAction(application, accepted)
    groups = findDuplicateGroups(
        application.allMovements if getattr(application, "duplicatesAllDates", False)
        else application.reportedMovements)
    showDuplicateGroups(
        application.duplicatesTable, groups, accepted,
        application.showAccepted.get(), application.categories,
        application.activeDateDescending,
        application.movementConcepts)
    application.loadConcepts(
        application.reportMovements(state["movements"]))


def refreshApplicationAction(application):
    if not finishRefreshEditors(application): return
    recordEditHistory(application)
    state = loadRefreshSnapshot(application)
    invalidDates, refundSetting = prepareRefreshPeriod(
        application, state)
    renderRefreshCharts(
        application, state, invalidDates, refundSetting)
    renderRefreshTables(application, state)
    application.updateSummary()
    application.applyColorMode(applyTableColors=False)
