from manageProjects import projectMaterialRows, projectRows


def loadProjectChartRows(connection, showFinished=False):
    rows = []
    for identifier, name, estimated, status, progress, spent, lines, days in (
            projectRows(connection)):
        if not showFinished and progress >= 100: continue
        budget = estimated or sum(
            material[4] for material in projectMaterialRows(
                connection, identifier))
        rows.append((
            name, budget, spent, int(budget * progress / 100),
            progress, status, identifier))
    return rows


def loadProjectChartOverview(connection, showFinished=False):
    budgetTotal = spentTotal = allocatedTotal = weightedProgress = 0
    progressTotal = projectCount = 0
    for identifier, name, estimated, status, progress, spent, lines, days in (
            projectRows(connection)):
        if not showFinished and progress >= 100: continue
        materials = projectMaterialRows(connection, identifier)
        budget = estimated or sum(material[4] for material in materials)
        budgetTotal += budget
        spentTotal += spent
        allocatedTotal += sum(material[4] for material in materials)
        weightedProgress += budget * progress
        progressTotal += progress
        projectCount += 1
    weighted = (
        weightedProgress / budgetTotal if budgetTotal else
        progressTotal / projectCount if projectCount else 0)
    return (
        budgetTotal, spentTotal, allocatedTotal, weighted)


def loadProjectDetailChart(
        connection, projectId):
    project = next((
        row for row in projectRows(connection)
        if row[0] == projectId), None)
    materials = projectMaterialRows(connection, projectId)
    if project is None: return (0, 0, 0, 0), []
    allocated = sum(material[4] for material in materials)
    return (
        (project[2] or allocated, project[5], allocated, project[4]),
        [(
            material[1], material[4], material[6], material[9], material[0])
         for material in materials])
