def detachDatabaseTabAction(self, tab, x, y):
    application = self.databaseApplications.get(str(tab))
    if application is None: return
    from refreshApplication import finishAllEditors
    if not finishAllEditors(application): return
    title = self.databaseTabs.tab(tab, "text")
    connection = application.connection
    self.databaseApplications.pop(str(tab), None)
    self.databaseTabs.forget(tab)
    application.contentWindow.destroy()
    window = tk.Toplevel(self.window)
    configureToolWindow(window, title, "1200x760")
    floating = self.__class__(window, connection)
    floating.detachedOwner = self
    window.detachedApplication = floating
    detachedTabs = ttk.Notebook(window)
    detachedFrame = ttk.Frame(detachedTabs, height=1)
    detachedTabs.add(detachedFrame, text=f"{title}  • drag to dock")
    packedChild = next((
        child for child in window.winfo_children()
        if child.winfo_manager() == "pack"), None)
    detachedTabs.pack(
        fill="x", **({"before": packedChild}
                     if packedChild is not None else {}))
    detachedTabs.configure(takefocus=True)
    floating.detachedTabs = detachedTabs
    detachedTabs.bind(
        "<Button-1>",
        lambda event: setattr(
            floating, "detachedDragOffset",
            (event.x_root, event.y_root,
             window.winfo_x(), window.winfo_y())))
    detachedTabs.bind(
        "<B1-Motion>",
        lambda event: self.moveDetachedTab(floating, event))
    detachedTabs.bind(
        "<ButtonRelease-1>",
        lambda event: self.finishDetachedTabDrag(floating, event))
    window.geometry(f"+{max(0, x)}+{max(0, y)}")
    window.protocol(
        "WM_DELETE_WINDOW",
        lambda: self.closeDetachedDatabase(floating))
    if not self.databaseTabs.tabs():
        self.addDatabaseTab(openDatabase(":memory:"))
    self.rememberTabs()


def moveDetachedTabAction(self, application, event):
    startX, startY, windowX, windowY = application.detachedDragOffset
    application.window.geometry(
        f"+{windowX + event.x_root - startX}"
        f"+{windowY + event.y_root - startY}")


def finishDetachedTabDragAction(self, application, event):
    if (self.databaseTabs.winfo_rootx()
            <= event.x_root <=
            self.databaseTabs.winfo_rootx()
            + self.databaseTabs.winfo_width()
            and self.databaseTabs.winfo_rooty()
            <= event.y_root <=
            self.databaseTabs.winfo_rooty()
            + self.databaseTabs.winfo_height()):
        self.dockDatabase(application)


def dockDatabaseAction(self, application):
    from refreshApplication import finishAllEditors
    if not finishAllEditors(application): return
    connection = application.connection
    application.window.destroy()
    if (len(self.databaseApplications) == 1
            and next(iter(
                self.databaseApplications.values())
                ).isEmptyTemporaryDatabase()):
        tab, current = next(iter(
            self.databaseApplications.items()))
        current.connection.close()
        self.databaseTabs.forget(tab)
        self.databaseApplications.clear()
    self.addDatabaseTab(
        connection,
        Path(connection.execute(
            "PRAGMA database_list").fetchone()[2])
        if connection.execute(
            "PRAGMA database_list").fetchone()[2] else None)


def closeDetachedDatabaseAction(self, application):
    from refreshApplication import finishAllEditors
    if not finishAllEditors(application): return
    if not application.confirmTemporary(): return
    application.connection.close()
    application.window.destroy()


def closeDatabaseTabAction(self, tab=None):
    workspace = self.tabWorkspace
    selected = tab or workspace.databaseTabs.select()
    application = workspace.databaseApplications.get(selected)
    from refreshApplication import finishAllEditors
    if (application is None or not finishAllEditors(application)
            or not application.confirmTemporary()): return
    frame = application.contentWindow
    if len(workspace.databaseApplications) == 1:
        application.connection.close()
        workspace.databaseApplications.pop(selected, None)
        workspace.databaseTabs.forget(frame)
        frame.destroy()
        workspace.addDatabaseTab(openDatabase(":memory:"))
        workspace.rememberTabs()
        return
    application.connection.close()
    workspace.databaseApplications.pop(selected, None)
    workspace.databaseTabs.forget(frame)
    frame.destroy()
    workspace.rememberTabs()


def closeAllDatabasesAction(self):
    applications = list(dict.fromkeys(
        self.databaseApplications.values()))
    applications.extend(
        detached for detached in (
            getattr(child, "detachedApplication", None)
            for child in self.window.winfo_children()
            if isinstance(child, tk.Toplevel))
        if detached is not None and detached not in applications)
    for application in applications:
        from refreshApplication import finishAllEditors
        if (not finishAllEditors(application)
                or not application.confirmTemporary()):
            return
    for child in self.window.winfo_children():
        if isinstance(child, tk.Toplevel):
            try: child.grab_release()
            except tk.TclError: pass
            child.destroy()
    for connection in dict.fromkeys(
            application.connection for application in applications):
        connection.close()
    self.rememberWindow()
    self.window.destroy()


def rememberWindowAction(self):
    try:
        state = self.window.state()
        rememberWindowGeometry(
            "zoomed" if state == "zoomed" else "normal",
            self.window.geometry())
    except (OSError, ValueError, tk.TclError) as error:
        messagebox.showwarning(
            "Settings", f"Cannot remember window position: {error}",
            parent=self.window)


def rememberTabsAction(self):
    paths = []
    activePath = None
    selected = self.databaseTabs.select()
    for tab in self.databaseTabs.tabs():
        application = self.databaseApplications[tab]
        path = application.connection.execute(
            "PRAGMA database_list").fetchone()[2]
        if not path: continue
        paths.append(path)
        if tab == selected: activePath = path
    try:
        rememberOpenDatabases(paths, activePath)
    except OSError as error:
        messagebox.showwarning(
            "Settings", f"Cannot remember open databases: {error}",
            parent=self.window)
