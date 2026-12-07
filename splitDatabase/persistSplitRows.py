class SaveSplitMixinPersistsplitrows:
    def groupSplitAssignments(self):
        byParent = {}
        for movementId, _, _, date, description, cents, account, _, factor, index, assignedCents in self.assignments:
            byParent.setdefault(movementId, []).append(
                (date, description, cents, Decimal(factor), account, index,
                 assignedCents))
        return byParent

    def createSplitTarget(self, originalConnection):
        if not (
                self.createNewDatabase.get()
                and self.onCreateDatabase is not None):
            return originalConnection, None
        sourcePath = originalConnection.execute(
            "PRAGMA database_list").fetchone()[2]
        initialName = (
            f"{Path(sourcePath).stem}-split.sqlite3"
            if sourcePath else "split.sqlite3")
        path = filedialog.asksaveasfilename(
            parent=self.window, title="Create split database",
            initialfile=initialName, defaultextension=".sqlite3",
            filetypes=(("SQLite database", "*.sqlite3"),),
            confirmoverwrite=False)
        if not path: return None
        createdPath = Path(path)
        createdPathExisted = createdPath.exists()
        try:
            saveDatabase(originalConnection, createdPath)
            return openExistingDatabase(createdPath), createdPath
        except (FileExistsError, OSError, sqlite3.Error, ValueError) as error:
            if not createdPathExisted and createdPath.exists():
                try: createdPath.unlink()
                except OSError: pass
            messagebox.showerror(
                "Create split database failed", str(error),
                parent=self.window)
            return None

    def persistSplitGroup(self, connection, movementId, details, concepts):
        movement = connection.execute(
            "SELECT date, type, description, cents, account, "
            "duplicateAccepted FROM movements WHERE id = ?",
            (movementId,)).fetchone()
        if movement is None:
            raise ValueError(f"Movement #{movementId} is already split.")
        parentCategory = connection.execute(
            "SELECT category FROM concept_categories WHERE description = ?",
            (movement[2],)).fetchone()
        originalConcept = concepts.get(movementId, movement[2])
        connection.execute(
            "INSERT INTO decomposition_original_movements "
            "(movementId, date, type, description, cents, account, "
            "duplicateAccepted, originalConcept) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (movementId, *movement, concepts.get(movementId, "")))
        assigned = sum(
            assignedCents
            for _, _, _, _, _, _, assignedCents in details)
        if assigned < movement[3]:
            details.append((
                max(detail[0] for detail in details),
                originalConcept, movement[3] - assigned,
                Decimal("1"), movement[4], None,
                movement[3] - assigned))
        for detail in details:
            self.persistSplitDetail(
                connection, movementId, movement, parentCategory, detail)
        connection.execute(
            "DELETE FROM movements WHERE id = ?", (movementId,))

    def persistSplitDetail(
            self, connection, movementId, movement, parentCategory, detail):
        sourceDate, description, cents, factor, account, sourceIndex, assigned = detail
        cursor = connection.execute(
            "INSERT INTO movements "
            "(date, type, description, cents, account) "
            "VALUES (?, ?, ?, ?, ?)",
            (splitMovementDate(
                movement[0], sourceDate, self.keepParentDate.get()),
             movement[1], description, assigned, account or movement[4]))
        connection.execute(
            "INSERT INTO decomposition_created_movements "
            "(movementId, createdMovementId) VALUES (?, ?)",
            (movementId, cursor.lastrowid))
        if sourceIndex is not None and sourceIndex not in self.manualRows:
            self.persistChildSource(connection, cursor.lastrowid, sourceIndex)
        fallbackCategory = parentCategory[0] if parentCategory else ""
        childCategory = (
            fallbackCategory if sourceIndex is None
            else self.splitCategory(description, fallbackCategory))
        if childCategory:
            connection.execute(
                "INSERT OR IGNORE INTO concepts (name) VALUES (?)",
                (childCategory,))
        connection.execute(
            "UPDATE concept_categories SET category = ? "
            "WHERE description = ?", (childCategory, description))

    def persistChildSource(self, connection, createdId, sourceIndex):
        _, childDate, childDescription, childCents, childAccount = \
            self.previewCandidates[sourceIndex]
        connection.execute(
            "INSERT INTO decomposition_child_sources "
            "(createdMovementId, sourceDatabase, sourceDate, "
            "sourceDescription, sourceCents, sourceAccount) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (createdId, self.childSourceDatabase(), childDate,
             childDescription, childCents, childAccount))
