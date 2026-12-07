def getAcceptedDuplicates(connection):
    return {row[0] for row in connection.execute("SELECT id FROM movements WHERE duplicateAccepted = 1")}
