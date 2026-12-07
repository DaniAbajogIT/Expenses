class ManageApplicationFilesMixin:
    def newFile(self):
        return newFileAction(self, openDatabase)

    def clearAllDatabases(self):
        return clearAllDatabasesAction(self, openDatabase)

    def clearActiveDatabase(self):
        return clearActiveDatabaseAction(self, openDatabase)

    def clearProjects(self):
        return clearProjectsAction(self)

    def isEmptyTemporaryDatabase(self):
        return (self.isTemporary
                and self.connection.total_changes <= self.temporaryChangeBaseline)

    def openFile(self):
        return openFileAction(
            self, openExistingDatabase, rememberDatabase)

    def closeFiles(self):
        return closeFilesAction(self, openDatabase)

    def saveFile(self):
        return saveFileAction(self)

    def undoEdit(self, event=None):
        return undoEditHistory(self)

    def redoEdit(self, event=None):
        return redoEditHistory(self)

    def saveAllFiles(self):
        return saveAllFilesAction(
            self, saveDatabase, openExistingDatabase, rememberDatabase)

    def saveFileAs(self):
        return saveFileAsAction(
            self, saveDatabase, openExistingDatabase, rememberDatabase)

    def confirmTemporary(self):
        return confirmTemporaryAction(self)

    def close(self):
        return closeAction(self)
