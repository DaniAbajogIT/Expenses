from manageProjects import materialRows, projectMaterialRows, projectRows
from projectTickets.loadProjectData import isProjectPhase


def loadProjectChartData(connection, showFinished=False):
    rows = []
    budgetTotal = spentTotal = allocatedTotal = weightedProgress = 0
    progressTotal = projectCount = 0
    for identifier, name, estimated, status, progress, spent, lines, days in (
            projectRows(connection)):
        if not showFinished and progress >= 100: continue
        materials = projectMaterialRows(connection, identifier)
        budget = estimated or sum(
            material[4] for material in materials)
        rows.append((
            name, budget, spent, int(budget * progress / 100),
            progress, status, identifier))
        budgetTotal += budget
        spentTotal += spent
        allocatedTotal += sum(
            material[4] for material in materials
            if not isProjectPhase(material[1]))
        weightedProgress += budget * progress
        progressTotal += progress
        projectCount += 1
    weighted = (
        weightedProgress / budgetTotal if budgetTotal else
        progressTotal / projectCount if projectCount else 0)
    return rows, (
        budgetTotal, spentTotal, allocatedTotal, weighted)


def loadProjectChartRows(connection, showFinished=False):
    return loadProjectChartData(connection, showFinished)[0]


def loadProjectChartOverview(connection, showFinished=False):
    return loadProjectChartData(connection, showFinished)[1]


def loadProjectDetailChart(
        connection, projectId):
    project = next((
        row for row in projectRows(connection)
        if row[0] == projectId), None)
    materials = materialRows(connection, projectId)
    if project is None: return (0, 0, 0, 0), []
    allocated = sum(
        material.budgetCents for material in materials
        if not isProjectPhase(material.name))
    return (
        (project[2] or allocated, project[5], allocated, project[4]),
        [(
            (
                material.name if isProjectPhase(material.name)
                else f"{material.name} "
                f"({'P' if material.productId is not None else 'M'})"),
            material.budgetCents, material.spentCents,
            material.progress, material.identifier)
         for material in materials])


def loadProjectDetailPhaseChart(connection, projectId):
    phases = []
    phaseLabels = {}
    current = None
    for material in projectMaterialRows(connection, projectId):
        identifier = material[0]
        name = material[1]
        progress = material[9]
        if isProjectPhase(name):
            current = [name, 0, 0, progress, identifier]
            phases.append(current)
        elif current is not None:
            phaseLabels[identifier] = current[0]
            current[1] += material[4]
            current[2] += material[6]
    return (
        [tuple(phase) for phase in phases],
        phaseLabels)
