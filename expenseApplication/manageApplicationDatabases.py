class ManageApplicationDatabasesMixin:
    def addDatabaseTab(self, connection, path=None):
        return addDatabaseTabAction(self, connection, rememberDatabase, path)

    def activateDatabaseTab(self, event=None):
        return activateDatabaseTabAction(self, event)

    def startDatabaseTabDrag(self, event):
        return startDatabaseTabDragAction(self, event)

    def dragDatabaseTab(self, event):
        return dragDatabaseTabAction(self, event)

    def finishDatabaseTabDrag(self, event):
        return finishDatabaseTabDragAction(self, event)

    def detachDatabaseTab(self, tab, x, y):
        return detachDatabaseTabAction(self, tab, x, y)

    def moveDetachedTab(self, application, event):
        return moveDetachedTabAction(self, application, event)

    def finishDetachedTabDrag(self, application, event):
        return finishDetachedTabDragAction(self, application, event)

    def dockDatabase(self, application):
        return dockDatabaseAction(self, application)

    def closeDetachedDatabase(self, application):
        return closeDetachedDatabaseAction(self, application)

    def orderedDatabaseChoices(self):
        return orderedDatabaseChoicesAction(self)

    def showDatabaseTabMenu(self, event):
        return showDatabaseTabMenuAction(self, event)

    def closeContextDatabaseTab(self):
        return closeContextDatabaseTabAction(self)

    def closeDatabaseTab(self, tab=None):
        return closeDatabaseTabAction(self, tab)

    def closeAllDatabases(self):
        return closeAllDatabasesAction(self)

    def rememberWindow(self):
        return rememberWindowAction(self)

    def rememberTabs(self):
        return rememberTabsAction(self)
