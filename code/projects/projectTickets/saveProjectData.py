from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from parseBankAmount import parseBankAmount
from projectTickets.calculateProjectBudget import updateProjectBudget
from projectTickets.loadProjectData import (
    PROJECT_STATUSES, isProjectPhase, syncProjectPhaseBudgets,
    syncProjectPhaseProgress)
from validateDate import validateDate


def saveProject(
        connection, name, estimated="", status="Planned",
        identifier=None, progress=0, days=1):
    name = " ".join(name.split())
    if not name: raise ValueError("Enter a project name.")
    if status not in PROJECT_STATUSES:
        raise ValueError("Choose a valid status.")
    try: progress = int(progress)
    except (TypeError, ValueError):
        raise ValueError("Progress must be a percentage from 0 to 100.") from None
    if not 0 <= progress <= 100:
        raise ValueError("Progress must be a percentage from 0 to 100.")
    try: days = int(days)
    except (TypeError, ValueError):
        raise ValueError("Days must be at least 1.") from None
    if days < 1: raise ValueError("Days must be at least 1.")
    with connection:
        if identifier is None:
            sortOrder = connection.execute(
                "SELECT COALESCE(MAX(sortOrder), 0) + 1 FROM projects").fetchone()[0]
            return connection.execute(
                "INSERT INTO projects "
                "(name, estimatedCents, status, progress, days, sortOrder) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (name, 0, status, progress, days, sortOrder)).lastrowid
        if connection.execute(
                "UPDATE projects SET name = ?, status = ?, "
                "progress = ?, days = ? WHERE id = ?",
                (name, status, progress, days, identifier)
        ).rowcount != 1:
            raise ValueError("The project no longer exists.")
    return identifier


def saveProjectOrderMode(connection, mode):
    if mode not in ("manual", "progressAscending", "progressDescending"):
        raise ValueError("Invalid project order.")
    with connection:
        connection.execute(
            "INSERT INTO app_settings (key, value) VALUES ('project_order', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (mode,))


def saveProjectOrder(connection, projectIds):
    identifiers = [int(identifier) for identifier in projectIds]
    with connection:
        existing = [row[0] for row in connection.execute("SELECT id FROM projects")]
        if set(identifiers) != set(existing) or len(identifiers) != len(existing):
            raise ValueError("The project list changed; refresh and try again.")
        connection.executemany(
            "UPDATE projects SET sortOrder = ? WHERE id = ?",
            ((position, identifier) for position, identifier in enumerate(identifiers, 1)))
        connection.execute(
            "INSERT INTO app_settings (key, value) VALUES ('project_order', 'manual') "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value")




def enableProjectBudget(connection, projectId):
    with connection:
        connection.execute(
            "UPDATE projects SET budgetCreated = 1 WHERE id = ?",
            (projectId,))


def deleteProject(connection, projectId):
    with connection:
        connection.execute(
            "UPDATE movement_items SET projectId = -1, materialId = -1 "
            "WHERE materialId IN "
            "(SELECT id FROM project_materials WHERE projectId = ?)",
            (projectId,))
        connection.execute(
            "DELETE FROM project_material_movements WHERE materialId IN "
            "(SELECT id FROM project_materials WHERE projectId = ?)",
            (projectId,))
        connection.execute(
            "UPDATE movement_items SET projectId = -1, materialId = -1 "
            "WHERE projectId = ?", (projectId,))
        connection.execute(
            "DELETE FROM project_movements WHERE projectId = ?",
            (projectId,))
        connection.execute(
            "DELETE FROM project_materials WHERE projectId = ?",
            (projectId,))
        if connection.execute(
                "DELETE FROM projects WHERE id = ?",
                (projectId,)).rowcount != 1:
            raise ValueError("The project no longer exists.")


def saveMaterialOrder(connection, projectId, materialIds):
    materialIds = [int(materialId) for materialId in materialIds
                   if str(materialId).isdigit()]
    existing = [
        row[0] for row in connection.execute(
            "SELECT id FROM project_materials "
            "WHERE projectId = ? ORDER BY sortOrder, id",
            (projectId,))]
    if set(materialIds) != set(existing) or len(materialIds) != len(existing):
        raise ValueError("The material list changed; refresh and try again.")
    with connection:
        connection.executemany(
            "UPDATE project_materials SET sortOrder = ? WHERE id = ? "
            "AND projectId = ?",
            ((position, materialId, projectId)
             for position, materialId in enumerate(materialIds, 1)))
        syncProjectPhaseProgress(connection, projectId)
        syncProjectPhaseBudgets(connection, projectId)
        updateProjectBudget(connection, projectId)


def deleteMaterial(connection, identifier):
    project = connection.execute(
        "SELECT projectId FROM project_materials WHERE id = ?",
        (identifier,)).fetchone()
    if project is None:
        raise ValueError("The material no longer exists.")
    with connection:
        connection.execute(
            "DELETE FROM project_material_movements "
            "WHERE materialId = ?", (identifier,))
        connection.execute(
            "UPDATE movement_items SET projectId = ?, materialId = NULL "
            "WHERE materialId = ?", (project[0], identifier))
        if connection.execute(
                "DELETE FROM project_materials WHERE id = ?",
                (identifier,)).rowcount != 1:
            raise ValueError("The material no longer exists.")
        syncProjectPhaseProgress(connection, project[0])
        syncProjectPhaseBudgets(connection, project[0])
        updateProjectBudget(connection, project[0])

from calculateMaterialBudget import calculateAutomaticBudget
from projectTickets.saveProjectMaterial import saveMaterial
from bindModuleFunctions import bindModuleFunctions
bindModuleFunctions(
    globals(), ['calculateAutomaticBudget', 'saveMaterial'])
