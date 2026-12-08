from collections import defaultdict
from tkinter import messagebox

from formatAmount import formatAmount
from movementItems import loadTicketItemsByIds
from projectTickets.loadProjectData import (
    isProjectPhase, materialRows, projectObjects)


def getTicketBudgetOverruns(connection, ticketIds, items, autoAssignMaterial=False):
    ticketIds = tuple(dict.fromkeys(ticketIds))
    oldItems = loadTicketItemsByIds(connection, ticketIds)
    projects = {project.identifier: project for project in projectObjects(connection)}
    materials = {
        projectId: materialRows(connection, projectId)
        for projectId in projects}
    materialById = {
        material.identifier: material
        for rows in materials.values() for material in rows}
    automatic = {
        row[0] for row in connection.execute(
            "SELECT id FROM project_materials WHERE automaticBudget = 1")}
    projectDelta = defaultdict(int)
    budgetDelta = defaultdict(int)
    materialDelta = defaultdict(int)

    def phaseChildren(projectMaterials, phaseId):
        found = False
        children = []
        for candidate in projectMaterials:
            if candidate.identifier == phaseId:
                found = True
                continue
            if not found: continue
            if isProjectPhase(candidate.name): break
            children.append(candidate)
        return children

    def applyItem(item, sign, assign):
        projectId = item.projectId
        material = materialById.get(item.materialId)
        if material is not None: projectId = material.projectId
        if projectId not in projects: return
        projectMaterials = materials[projectId]
        if assign and item.materialId is None:
            productId = item.productId
            if productId in (None, -1):
                matches = connection.execute(
                    "SELECT id FROM products WHERE concept = ? COLLATE NOCASE",
                    (" ".join(item.concept.split()),)).fetchall()
                if len(matches) == 1: productId = matches[0][0]
            matches = [candidate for candidate in projectMaterials if candidate.productId == productId]
            if productId and len(matches) == 1: material = matches[0]
        cents = item.totalCents()
        projectDelta[projectId] += sign * cents
        if material is not None and isProjectPhase(material.name):
            allocations = [
                (candidate, cents)
                for candidate in
                phaseChildren(projectMaterials, material.identifier)]
            if allocations:
                quotient, remainder = divmod(
                    abs(cents), len(allocations))
                direction = -1 if cents < 0 else 1
                allocations = [
                    (candidate, direction * (
                        quotient + (index < remainder)))
                    for index, (candidate, _) in
                    enumerate(allocations)]
        elif material is not None:
            allocations = [(material, cents)]
        elif projectMaterials:
            allocationMaterials = [
                candidate for candidate in projectMaterials
                if not isProjectPhase(candidate.name)]
            if allocationMaterials:
                quotient, remainder = divmod(
                    abs(cents), len(allocationMaterials))
                direction = -1 if cents < 0 else 1
                allocations = [
                    (candidate, direction * (
                        quotient + (index < remainder)))
                    for index, candidate in enumerate(
                        allocationMaterials)]
            else:
                budgetDelta[projectId] += sign * cents
                allocations = []
        else:
            budgetDelta[projectId] += sign * cents
            allocations = []
        for candidate, amount in allocations:
            materialDelta[candidate.identifier] += sign * amount
            if candidate.identifier in automatic:
                budgetDelta[projectId] += sign * amount

    for ticketItems in oldItems.values():
        for item in ticketItems: applyItem(item, -1, False)
    for item in items: applyItem(item, 1, autoAssignMaterial)

    for ticketId in ticketIds:
        if oldItems[ticketId] or not any(item.ticketId == ticketId for item in items): continue
        movement = connection.execute(
            "SELECT movementId FROM tickets WHERE id = ?", (ticketId,)).fetchone()
        if not movement or movement[0] is None: continue
        projectMovement = connection.execute(
            "SELECT pm.projectId, m.cents FROM project_movements pm "
            "JOIN movements m ON m.id = pm.movementId WHERE pm.movementId = ?",
            (movement[0],)).fetchone()
        if projectMovement: projectDelta[projectMovement[0]] -= projectMovement[1]
        materialMovement = connection.execute(
            "SELECT pm.materialId, m.cents FROM project_material_movements pm "
            "JOIN movements m ON m.id = pm.movementId WHERE pm.movementId = ?",
            (movement[0],)).fetchone()
        if materialMovement: materialDelta[materialMovement[0]] -= materialMovement[1]

    overruns = []
    for projectId, project in projects.items():
        spent = project.spentCents + projectDelta[projectId]
        budget = project.estimatedCents + budgetDelta[projectId]
        if max(0, spent - budget) > max(0, project.spentCents - project.estimatedCents):
            overruns.append((f"Project {project.name}", spent, budget))
        for material in materials[projectId]:
            delta = (
                sum(materialDelta[child.identifier]
                    for child in phaseChildren(
                        materials[projectId], material.identifier))
                if isProjectPhase(material.name)
                else materialDelta[material.identifier])
            spent = material.spentCents + delta
            budget = material.budgetCents + (delta if material.identifier in automatic else 0)
            if max(0, spent - budget) > max(0, material.spentCents - material.budgetCents):
                overruns.append((f"Material {project.name} / {material.name}", spent, budget))
    return overruns


def confirmTicketBudget(connection, parent, ticketIds, items, autoAssignMaterial=False):
    overruns = getTicketBudgetOverruns(connection, ticketIds, items, autoAssignMaterial)
    if not overruns: return True
    details = "\n".join(
        f"{name}: {formatAmount(spent)} / {formatAmount(budget)}"
        for name, spent, budget in overruns)
    return messagebox.askyesno(
        "Budget exceeded",
        f"The ticket items would exceed the budget:\n\n{details}\n\nContinue?",
        parent=parent, icon="warning", default="yes")
