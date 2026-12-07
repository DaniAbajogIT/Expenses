from deleteMovements import deleteMovements


def deleteMovement(connection, identifier):
    deleteMovements(connection, [identifier])
