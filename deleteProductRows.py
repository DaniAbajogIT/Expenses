class DeleteProductRowsMixin:
    def deleteSelected(self):
        identifiers = [
            int(item) for item in self.table.selection()
            if item != "__new"]
        if not identifiers: return
        products = [
            self.productsById[identifier]
            for identifier in identifiers
            if identifier in self.productsById]
        usages = [
            (product.name, usage)
            for product in products
            for usage in productUsageRows(
                self.connection, product.identifier)]
        if usages:
            if not self.confirmProductDeletion(products, usages): return
        elif not messagebox.askyesno(
                "Delete products",
                f"Delete {len(identifiers)} selected catalog product(s)?",
                parent=self):
            return
        self.cancelEdit()
        try:
            deleteProducts(self.connection, identifiers)
        except (sqlite3.Error, ValueError) as error:
            messagebox.showerror(
                "Delete product failed", str(error), parent=self)
            return
        for identifier in identifiers:
            if self.table.exists(str(identifier)):
                self.table.delete(str(identifier))
            self.productsById.pop(identifier, None)
        self.ensureDraftRow()
        self.loadEditedRows()
        self.summary.set(
            f" | Products: {len(self.productsById)}  | New row")
        self.scheduleChange()

    def confirmProductDeletion(self, products, usages):
        confirmed = tk.BooleanVar(value=False)
        window = tk.Toplevel(self)
        configureToolWindow(
            window, "Delete products used by tickets", "1100x520")
        window.transient(self.winfo_toplevel())
        frame = ttk.Frame(window, padding=12)
        frame.pack(fill="both", expand=True)
        names = ", ".join(product.name for product in products)
        ttk.Label(
            frame,
            text=(
                f"Selected: {names}\n"
                f"They are used by {len(usages)} ticket item(s). "
                "Deleting will remove the catalog link and keep the "
                "ticket item as Unknown."),
            wraplength=1000).pack(anchor="w", pady=(0, 8))
        table = ttk.Treeview(
            frame, columns=(
                "date", "ticket", "product", "item", "units",
                "price", "total", "project", "material"),
            show="headings", selectmode="browse")
        for column, title, width in (
                ("date", "Date", 95),
                ("ticket", "Ticket", 180),
                ("product", "Product", 160),
                ("item", "Ticket item", 170),
                ("units", "Units", 65),
                ("price", "Price / unit", 100),
                ("total", "Total", 100),
                ("project", "Project", 130),
                ("material", "Material", 130)):
            table.heading(column, text=title)
            table.column(column, width=width)
        table.pack(fill="both", expand=True)
        for name, usage in usages:
            _, date, ticket, concept, units, price, total, \
                project, material, magnitude, supplier, \
                ticketTotal, movementTotal, movementId = usage
            table.insert(
                "", "end", values=(
                    date, ticket, name, concept, units,
                    formatAmount(price), formatAmount(total),
                    project or "", material or ""))
        actions = ttk.Frame(frame)
        actions.pack(fill="x", pady=(10, 0))
        ttk.Button(
            actions, text="Cancel",
            command=window.destroy).pack(side="right")
        def confirm():
            confirmed.set(True)
            window.destroy()
        ttk.Button(
            actions, text="Delete products",
            command=confirm).pack(side="right", padx=(0, 8))
        window.protocol("WM_DELETE_WINDOW", window.destroy)
        window.bind("<Escape>", lambda event: window.destroy())
        window.after_idle(window.grab_set)
        window.wait_window()
        return confirmed.get()
