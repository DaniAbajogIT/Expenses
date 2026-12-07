


class ManageExpenseCategoriesMixinActions7Mixin:
    def importCategoryReference(self, loadFile=False):
        path = None
        if loadFile:
            try:
                path = filedialog.askopenfilename(
                    parent=self.window, title="Load ConceptsCategory",
                    filetypes=(
                        ("Table files", "*.csv *.tsv *.txt *.xlsx"),
                        ("CSV files", "*.csv"),
                        ("All files", "*.*")))
            except tk.TclError as error:
                messagebox.showerror(
                    "Load file failed", str(error),
                    parent=self.window)
                return
            if not path: return
        workspace = self.tabWorkspace
        choices = (
            workspace.orderedDatabaseChoices()
            if workspace is not None and not loadFile
            else [("Active database", self.connection)])
        onSave = (
            workspace.refreshDatabaseApplications
            if workspace is not None and not loadFile else self.refresh)
        view = CategoryReferenceView(
            self.window, self.connection, onSave,
            databaseChoices=choices, showSaved=not loadFile,
            unified=not loadFile)
        if path: view.loadTablePath(path)
        return view
