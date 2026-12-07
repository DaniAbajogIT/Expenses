def addDatabaseTabAction(self, connection, rememberDatabase, path=None):
    current = self.databaseApplications.get(
        self.databaseTabs.select())
    tabIndex = (
        current.tabs.index(current.tabs.select())
        if current is not None else
        getattr(self, "activeApplicationTab", 0))
    if path:
        try:
            rememberDatabase(path)
        except OSError as error:
            connection.close()
            messagebox.showerror("Open failed", str(error), parent=self.window)
            return
    frame = ttk.Frame(self.databaseTabs)
    title = Path(path).name if path else "Untitled (unsaved)"
    self.databaseTabs.add(frame, text=title)
    application = self.__class__(frame, connection, workspace=self)
    if 0 <= tabIndex < len(application.tabs.tabs()):
        application.tabs.select(tabIndex)
        self.activeApplicationTab = tabIndex
    self.databaseApplications[str(frame)] = application
    self.databaseTabs.select(frame)
    self.window.config(menu=application.menu)
    self.rememberTabs()
    return application


def activateDatabaseTabAction(self, event=None):
    selected = self.databaseTabs.select()
    application = self.databaseApplications.get(selected)
    if application is not None:
        tabIndex = getattr(self, "activeApplicationTab", 0)
        if 0 <= tabIndex < len(application.tabs.tabs()):
            application.tabs.select(tabIndex)
        self.window.config(menu=application.menu)
        self.rememberTabs()


def startDatabaseTabDragAction(self, event):
    try:
        self.draggedDatabaseTab = self.databaseTabs.index(
            f"@{event.x},{event.y}")
    except tk.TclError:
        self.draggedDatabaseTab = None


def dragDatabaseTabAction(self, event):
    if self.draggedDatabaseTab is None: return
    try:
        target = self.databaseTabs.index(f"@{event.x},{event.y}")
    except tk.TclError:
        return
    if target != self.draggedDatabaseTab:
        tab = self.databaseTabs.tabs()[self.draggedDatabaseTab]
        self.databaseTabs.insert(target, tab)
        self.draggedDatabaseTab = target
        self.databaseTabs.select(tab)


def finishDatabaseTabDragAction(self, event):
    tabIndex = self.draggedDatabaseTab
    self.draggedDatabaseTab = None
    if tabIndex is None: return
    tabs = self.databaseTabs.tabs()
    if tabIndex >= len(tabs): return
    inside = (
        self.databaseTabs.winfo_rootx()
        <= event.x_root <=
        self.databaseTabs.winfo_rootx()
        + self.databaseTabs.winfo_width()
        and self.databaseTabs.winfo_rooty()
        <= event.y_root <=
        self.databaseTabs.winfo_rooty()
        + self.databaseTabs.winfo_height())
    if not inside:
        self.detachDatabaseTab(tabs[tabIndex], event.x_root, event.y_root)
    else:
        self.rememberTabs()


def orderedDatabaseChoicesAction(self):
    activeTab = self.databaseTabs.select()
    ordered = sorted(
        self.databaseTabs.tabs(),
        key=lambda tab: tab != activeTab)
    return [
        (self.databaseTabs.tab(tab, "text"),
         self.databaseApplications[tab].connection)
        for tab in ordered
    ]


def showDatabaseTabMenuAction(self, event):
    try:
        tab = self.databaseTabs.tabs()[self.databaseTabs.index(f"@{event.x},{event.y}")]
    except (IndexError, tk.TclError):
        return "break"
    self.databaseTabs.select(tab)
    self.contextDatabaseTab = tab
    try:
        self.databaseTabMenu.tk_popup(event.x_root, event.y_root)
    finally:
        self.databaseTabMenu.grab_release()
    return "break"


def closeContextDatabaseTabAction(self):
    if self.contextDatabaseTab is not None:
        self.closeDatabaseTab(self.contextDatabaseTab)
