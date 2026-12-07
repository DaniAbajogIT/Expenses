class ImportViewSaveimportselection:
    def importSelected(self):
        if self.loadedSource is None or self.loadedSource != self.getSource():
            messagebox.showerror("Table not updated", "Prepare the table again before importing.", parent=self.window)
            return
        selection = self.table.selection()
        if not selection:
            messagebox.showinfo("Import", "Select the rows to import.", parent=self.window)
            return
        indices = [self.fields[key].current() - 1 for key in ("date", "description", "amount", "account")]
        required = indices[:3]
        if min(required) < 0 or len(set(required)) != 3 or (indices[3] >= 0 and indices[3] in required):
            messagebox.showerror("Invalid columns", "Select distinct columns for date, description and amount.", parent=self.window)
            return
        connection = self.getConnection()
        rows = []
        zeroTypes = {}
        skipped = 0
        titles = [self.tableFilter.titles[column] for column in self.table["columns"]]
        invalidItems = []
        for item in sorted(selection, key=int):
            index = int(item)
            row = self.rows[index]
            values = [
                row[column] if 0 <= column < len(row) else ""
                for column in indices]
            values[0] = self.table.set(item, str(indices[0]))
            if values[2] is None or not str(values[2]).strip(): continue
            movement = (self.rowNumbers[index], *values)
            try:
                parseMovement(
                    movement, findZeroType(titles, row))
            except ValueError:
                invalidItems.append(item)
        invalidPositions = {
            item: position
            for position, item in enumerate(invalidItems, 1)}
        for item in sorted(selection, key=int):
            index = int(item)
            row = self.rows[index]
            values = [row[column] if 0 <= column < len(row) else "" for column in indices]
            values[0] = self.table.set(item, str(indices[0]))
            if values[2] is None or not str(values[2]).strip():
                skipped += 1
                continue
            movement = (self.rowNumbers[index], *values)
            zeroType = findZeroType(titles, row)
            try:
                parseMovement(movement, zeroType)
            except ValueError as error:
                self.table.focus(item)
                self.table.see(item)
                action, corrected, correctedType = showInvalidRow(
                    self.window, movement, titles, row, error,
                    invalidPositions[item], len(invalidItems))
                if action == "cancel": return
                if action == "skip": continue
                movement = corrected
                zeroType = correctedType or zeroType
            rows.append(movement)
            zeroTypes[movement[0]] = zeroType
        if not rows:
            messagebox.showinfo("Import", f"No rows remain to import. Rows with empty amounts skipped: {skipped}.", parent=self.window)
            return
        try:
            if self.getConnection() is not connection:
                raise ValueError("The active database changed. Start the import again.")
            if self.loadedSource != self.getSource() or self.table.selection() != selection:
                raise ValueError("The table or selection changed. Start the import again.")
            count = importMovements(connection, rows, zeroTypes)
            messagebox.showinfo("Import complete", f"Imported {count} movements. Empty amounts skipped: {skipped}.", parent=self.window)
            self.window.destroy()
        except (ValueError, sqlite3.Error) as error:
            messagebox.showerror("Import failed", str(error), parent=self.window)
            return
        self.onImport()
