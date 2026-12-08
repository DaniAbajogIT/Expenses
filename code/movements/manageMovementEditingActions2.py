


class ManageMovementEditingMixinActions2Mixin:
    def moveMovementEdit(self, column):
        sessions = {
            "description": self.movementConceptEdit,
            "category": self.movementCategoryEdit,
            "amount": self.movementAmountEdit}
        session = sessions[column]
        if session is None: return "break"
        table = session[0].master
        identifier = session[1] if column == "description" else session[4] if column == "category" else session[2]
        rows = table.get_children()
        item = next((row for row in rows if self.movementItem(row)[0] == identifier), None)
        if item is None: return "break"
        finish = {
            "description": self.finishMovementConceptEdit,
            "category": self.finishMovementCategoryEdit,
            "amount": self.finishMovementAmountEdit}[column]
        if not finish(): return "break"
        target = nextEditableCell(
            table, item, column, ("description", "category", "amount"), rows, item)
        if target and revealTableCell(table, *target):
            targetItem, targetColumn = target
            if targetColumn == "description": self.openMovementConcept(table, targetItem)
            elif targetColumn == "category": self.openMovementCategory(table, targetItem)
            else: self.openMovementAmount(table, targetItem)
        return "break"

    def finishMovementAmountEdit(self, event=None, refresh=True):
        if self.movementAmountEdit is None: return True
        editor, table, identifier, item, connection = self.movementAmountEdit
        if connection is not self.connection:
            self.cancelMovementAmountEdit()
            return True
        try:
            cents = abs(parseBankAmount(editor.get()))
            with connection:
                movement = connection.execute(
                    "SELECT cents FROM movements WHERE id = ?",
                    (identifier,)).fetchone()
                if movement is None:
                    raise ValueError("The movement no longer exists.")
                cursor = connection.execute(
                    "UPDATE movements SET cents = ? WHERE id = ?",
                    (cents, identifier))
                if cursor.rowcount != 1:
                    raise ValueError("The movement no longer exists.")
                self.restoreSplitReduction(
                    connection, identifier, movement[0], cents)
        except (ValueError, sqlite3.Error) as error:
            messagebox.showerror(
                "Amount failed", f"Cannot save movement amount: {error}",
                parent=self.window)
            editor.focus_set()
            return False
        editor.place_forget()
        self.movementAmountEdit = None
        if refresh: self.refresh()
        return True

    def restoreSplitReduction(
            self, connection, identifier, previousCents, newCents):
        reduction = previousCents - newCents
        if reduction <= 0: return
        split = connection.execute(
            "SELECT movementId FROM decomposition_created_movements "
            "WHERE createdMovementId = ?", (identifier,)).fetchone()
        if split is None: return
        original = connection.execute(
            "SELECT date, type, description, cents, account, "
            "duplicateAccepted, originalConcept "
            "FROM decomposition_original_movements WHERE movementId = ?",
            (split[0],)).fetchone()
        if original is None:
            raise ValueError("The original split movement no longer exists.")
        description = original[6] or original[2]
        remainder = connection.execute(
            "SELECT movement.id FROM decomposition_created_movements created "
            "JOIN movements movement "
            "ON movement.id = created.createdMovementId "
            "LEFT JOIN decomposition_child_sources source "
            "ON source.createdMovementId = created.createdMovementId "
            "WHERE created.movementId = ? "
            "AND created.createdMovementId != ? "
            "AND source.createdMovementId IS NULL "
            "AND movement.description = ? "
            "ORDER BY created.createdMovementId DESC LIMIT 1",
            (split[0], identifier, description)).fetchone()
        if remainder is not None:
            connection.execute(
                "UPDATE movements SET cents = cents + ? WHERE id = ?",
                (reduction, remainder[0]))
            return
        cursor = connection.execute(
            "INSERT INTO movements "
            "(date, type, description, cents, account, duplicateAccepted) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (original[0], original[1], description, reduction,
             original[4], original[5]))
        connection.execute(
            "INSERT INTO decomposition_created_movements "
            "(movementId, createdMovementId) VALUES (?, ?)",
            (split[0], cursor.lastrowid))

    def cancelMovementAmountEdit(self, event=None):
        if self.movementAmountEdit is not None:
            self.movementAmountEdit[0].place_forget()
        self.movementAmountEdit = None
        return "break"

    def movementItem(self, item):
        parts = str(item).split(":")
        if len(parts) == 2 and parts[0] == "local":
            return int(parts[1]), None
        return int(parts[0]), None

    def displayedMovementRows(self, movements):
        rows = []
        for identifier, movementDate, movementType, description, cents, account in movements:
            displayedType = ("Refund" if self.cardRefundsOffsetExpenses.get()
                             and isCardRefund(description, movementType, account)
                             else movementLabels.get(movementType, movementType))
            splitParent = self.splitMovementIds.get(identifier)
            displayedConcept = self.displayMovementConcept(
                identifier, description, splitParent)
            rows.append((
                str(identifier), identifier, movementDate, displayedType,
                displayedConcept,
                cents, account,
                self.movementCategory(identifier, description), None))
        rows.sort(key=lambda row: (row[2], row[0]),
                  reverse=self.activeDateDescending)
        return rows
