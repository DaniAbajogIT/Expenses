class TrackSplitSourcesMixin:
    def usedChildKeys(self):
        sourceNames = {
            self.childDatabase.get(), self.childSourceDatabase()}
        rows = self.connection.execute(
            "SELECT sourceDate, sourceDescription, "
            "sourceCents, sourceAccount "
            "FROM decomposition_child_sources "
            f"WHERE sourceDatabase IN "
            f"({','.join('?' for _ in sourceNames)})",
            tuple(sourceNames)).fetchall()
        return set(rows)

    def childSourceDatabase(self):
        childName = self.childDatabase.get()
        if childName == self.childFileLabel and self.childFilePath:
            return self.childFilePath
        connection = self.databaseChoices.get(childName)
        if connection is None: return childName
        path = next(
            (row[2] for row in connection.execute("PRAGMA database_list")
             if row[1] == "main"), "")
        return str(Path(path).resolve()).casefold() if path else childName
