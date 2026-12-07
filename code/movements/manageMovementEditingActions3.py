


class ManageMovementEditingMixinActions3Mixin:
    def showOriginalConceptMenu(self, event):
        table = event.widget
        if table.identify_region(event.x, event.y) != "cell": return
        item = table.identify_row(event.y)
        if not item: return "break"
        identifier, detailId = self.movementItem(item)
        selected = table.selection()
        if item not in selected:
            table.selection_set(item)
            selected = (item,)
        table.focus(item)
        identifiers = [
            self.movementItem(selectedItem)[0]
            for selectedItem in selected]
        menu = tk.Menu(table, tearoff=False)
        splitSeed = self.connection.execute(
            "SELECT movementId FROM decomposition_created_movements "
            "WHERE createdMovementId = ?", (identifier,)).fetchone()
        if splitSeed is not None:
            menu.add_command(
                label="Undo split",
                command=lambda: self.undoSplitMovement(splitSeed[0]))
        else:
            splitLabel = (
                "Split movements" if len(identifiers) > 1
                else "Split movement")
            menu.add_command(
                label="Split in other SQL...",
                command=lambda: self.openMovementDecomposition(
                    initialMovements=identifiers,
                    createNewDatabase=False,
                    splitInOtherSql=True))
            original = self.movementOriginals[identifier]
            category = self.movementCategory(identifier, original)
            menu.add_command(
                label="Split in category...",
                command=lambda: self.openMovementDecomposition(
                    initialMovements=identifiers,
                    initialCategory=category))
            menu.add_command(
                label="Split in categories...",
                command=lambda: self.openMovementDecomposition(
                    initialMovements=identifiers,
                    splitInCategories=True))
        menu.add_separator()
        menu.add_command(
            label="Previous month",
            command=lambda: self.moveMovementMonth(identifier, -1))
        menu.add_command(
            label="Next month",
            command=lambda: self.moveMovementMonth(identifier, 1))
        if self.connection.execute(
                "SELECT 1 FROM movement_original_dates WHERE movementId = ?",
                (identifier,)).fetchone():
            menu.add_command(
                label="Restore original date",
                command=lambda: self.restoreMovementDate(identifier))
        if (table.column(table.identify_column(event.x), "id") == "description"
                and detailId is None and identifier in self.movementConcepts):
            menu.add_command(label="View Original Concept",
                             command=lambda: self.viewOriginalConcept(identifier))
        menu.add_separator()
        if detailId is None:
            menu.add_command(
                label="Add ticket...",
                command=lambda: self.setMovementItems(identifier))
            menu.add_command(
                label="Add to project...",
                command=lambda: self.setMovementProject(identifier))
        if detailId is None:
            movementType = self.connection.execute(
                "SELECT type FROM movements WHERE id = ?",
                (identifier,)).fetchone()
            if movementType and movementType[0].casefold() in (
                    "gasto", "expense"):
                menu.add_separator()
                if self.connection.execute(
                        "SELECT 1 FROM income_corrections "
                        "WHERE expenseMovementId = ?",
                        (identifier,)).fetchone():
                    menu.add_command(
                        label="Undo income correction...",
                        command=lambda: self.undoIncomeCorrection(identifier))
                else:
                    menu.add_command(
                        label="Correct overstated income...",
                        command=lambda: self.correctOverstatedIncome(identifier))
        menu.add_command(
            label="Delete movement...",
            command=lambda: self.deleteOneMovement(identifier))
        menu.post(event.x_root, event.y_root)
        return "break"

    def moveMovementMonth(self, identifier, offset):
        return moveMovementMonthAction(self, identifier, offset)

    def restoreMovementDate(self, identifier):
        return restoreMovementDateAction(self, identifier)

    def undoSplitMovement(self, movementId):
        return undoSplitMovementAction(self, movementId)

    def deleteOneMovement(self, identifier):
        return deleteOneMovementAction(self, identifier)

    def correctOverstatedIncome(self, identifier):
        IncomeCorrectionView(
            self.window, self.connection, identifier, self.refresh)

    def setMovementItems(self, identifier):
        self.tabs.select(self.ticketsFrame)
        self.ticketsView.createTicket(identifier)

    def setMovementProject(self, identifier):
        MovementProjectView(
            self.window, self.connection, identifier, self.refresh)

    def undoIncomeCorrection(self, identifier):
        return undoIncomeCorrectionAction(
            self, identifier)

    def viewOriginalConcept(self, identifier):
        window = tk.Toplevel(self.window)
        scheduleToolWindowPlacement(window)
        window.title("View Original Concept")
        window.transient(self.window)
        frame = ttk.Frame(window, padding=12)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Original bank concept:", font=("TkDefaultFont", 9, "bold")).pack(anchor="w")
        ttk.Label(frame, text=self.movementOriginals[identifier], wraplength=420).pack(
            anchor="w", pady=(4, 10))
        ttk.Button(frame, text="Close", command=window.destroy).pack(anchor="e")
