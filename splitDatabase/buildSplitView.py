from splitDatabase.buildSplitDatabaseControls import BuildSplitDatabaseControlsMixin
from splitDatabase.buildSplitTables import BuildSplitTablesMixin
from splitDatabase.manageCategorySplit import ManageCategorySplitMixin
from splitDatabase.renderCategorySplit import RenderCategorySplitMixin
class BuildSplitViewMixin(BuildSplitDatabaseControlsMixin, BuildSplitTablesMixin, ManageCategorySplitMixin, RenderCategorySplitMixin):
    def __init__(self, parent, connection, onChange, dateDescending=False,
                 initialMovement=None, databaseChoices=None,
                 onCreateDatabase=None, initialCategories=None,
                 initialMonth=None, createNewDatabase=True,
                 initialCategory=None, initialMovements=None,
                 splitInCategories=False, splitInOtherSql=False):
        self.initializeSplitState(
            parent, connection, onChange, createNewDatabase,
            dateDescending, initialMovement, databaseChoices,
            onCreateDatabase, initialCategories, initialMonth,
            initialMovements)
        frame, databaseControls = self.buildSplitDatabaseControls(
            connection, initialCategory, initialMonth,
            splitInCategories, splitInOtherSql)
        self.buildSplitParentTable(frame, databaseControls)
        tableFrame = self.buildSplitDetailTable(frame)
        self.buildSplitChildControls(
            frame, tableFrame, initialCategory, initialMonth,
            splitInCategories)
        self.finishSplitView(frame, splitInCategories)


    def initializeSplitState(self, parent, connection, onChange, createNewDatabase, dateDescending, initialMovement, databaseChoices, onCreateDatabase, initialCategories, initialMonth, initialMovements):
        self.window = tk.Toplevel(parent)
        configureToolWindow(self.window, "Split Database Movement")
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.connection = connection
        self.onChange = onChange
        self.onCreateDatabase = onCreateDatabase
        self.createNewDatabase = tk.BooleanVar(
            value=createNewDatabase)
        self.dateDescending = dateDescending
        self.activeConnection = connection
        self.assignments = []
        self.categoryMappings = {}
        self.categorySplitAfter = None
        self.previewCandidates = []
        self.detailRows = []
        self.removedDetailKeys = set()
        self.included = {}
        self.factors = {}
        self.manualRows = set()
        self.covered = {}
        self.unlinkedParentIds = set()
        self.unlinkedDetailKeys = set()
        self.selectedParentIds = set(initialMovements or ())
        if initialMovement is not None:
            self.selectedParentIds.add(initialMovement)
        self.initialCategories = (
            set(initialCategories)
            if initialCategories is not None else None)
        self.initialMonth = initialMonth
        self.initialSelectionApplied = bool(self.selectedParentIds)
        rawChoices = databaseChoices or [
            ("Active database", connection)]
        self.databaseChoices = {}
        for index, (name, database) in enumerate(rawChoices, 1):
            label = name if name not in self.databaseChoices else f"{name} #{index}"
            self.databaseChoices[label] = database













    def changeParentDatabase(self, event=None):
        self.connection = self.databaseChoices[self.parentDatabase.get()]
        self.keepParentDate.set(self.readKeepParentDate())
        self.selectedParentIds.clear()
        self.refreshParentTable()
        self.refreshChildPreview()

    def changeChildDatabase(self, event=None):
        isCategorySplit = self.childDatabase.get() == self.CATEGORY_SPLIT
        if isCategorySplit:
            self.categoryExpenseControls.pack_forget()
            self.categorySplitControls.pack(
                side="left", padx=(8, 0),
                before=self.doNotUseButton)
            self.refreshCategorySplitRows()
            return
        self.categorySplitControls.pack_forget()
        if self.childDatabase.get() == self.CATEGORY_EXPENSE_MONTH:
            self.categoryExpenseChoices = tuple(
                row[0] for row in self.connection.execute(
                    "SELECT name FROM concepts ORDER BY name"))
            self.categoryExpensePicker.configure(
                values=self.categoryExpenseChoices)
            self.categoryExpenseControls.pack(
                side="left", padx=(8, 0), before=self.doNotUseButton)
            self.detailRows = []
            self.previewCandidates.clear()
            self.childCategories = {}
            self.recalculate()
            return
        self.categoryExpenseControls.pack_forget()
        if self.childDatabase.get() == self.IMPORT_CLIPBOARD:
            self.openClipboardImport()
            return
        if self.childDatabase.get() == self.SELECT_DATABASE:
            self.selectSavedChildDatabase()
            return
        self.removedDetailKeys.clear()
        self.refreshChildPreview()









