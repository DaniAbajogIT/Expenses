


class ManageMovementEditingMixinActions4Mixin:
    def finishMovementConceptEdit(self, event=None, refresh=True):
        if self.movementConceptEdit is None: return True
        editor, identifier, original, connection = self.movementConceptEdit
        if connection is not self.connection:
            self.cancelMovementConceptEdit()
            return True
        concept = cleanConceptMetadata(editor.get())
        try:
            with connection:
                previousKey = self.movementConcepts.get(
                    identifier, original)
                previousCategory = self.categories.get(previousKey, "")
                if not concept or normalizeConcept(concept) == normalizeConcept(original):
                    connection.execute("DELETE FROM movement_concepts WHERE movementId = ?", (identifier,))
                else:
                    connection.execute(
                        "INSERT INTO movement_concepts (movementId, concept) VALUES (?, ?) "
                        "ON CONFLICT(movementId) DO UPDATE SET concept = excluded.concept",
                        (identifier, concept))
                    if previousCategory:
                        connection.execute(
                            "INSERT INTO concept_categories "
                            "(description, category) VALUES (?, ?) "
                            "ON CONFLICT(description) DO UPDATE "
                            "SET category = excluded.category "
                            "WHERE concept_categories.category = ''",
                            (concept, previousCategory))
        except (sqlite3.Error, ValueError) as error:
            messagebox.showerror("Concept failed", f"Cannot save movement concept: {error}", parent=self.window)
            return False
        editor.place_forget()
        self.movementConceptEdit = None
        if not concept or normalizeConcept(concept) == normalizeConcept(original):
            self.movementConcepts.pop(identifier, None)
        else:
            self.movementConcepts[identifier] = concept
            if previousCategory:
                if not self.categories.get(concept):
                    self.categories[concept] = previousCategory
        self.hideOriginalMovementConcept()
        if refresh: self.refresh()
        return True

    def cancelMovementConceptEdit(self, event=None):
        if self.movementConceptEdit is not None:
            self.movementConceptEdit[0].place_forget()
        self.movementConceptEdit = None
        self.hideOriginalMovementConcept()
        return "break"

    def showOriginalMovementConcept(self, event):
        table = event.widget
        if table.identify_region(event.x, event.y) != "cell":
            return self.hideOriginalMovementConcept()
        item = table.identify_row(event.y)
        if not item: return self.hideOriginalMovementConcept()
        identifier, detailId = self.movementItem(item)
        text = self.movementItemTooltipText(
            identifier, detailId is not None)
        if not text: return self.hideOriginalMovementConcept()
        if self.originalConceptTooltip is None:
            self.originalConceptTooltip = tk.Toplevel(self.window)
            self.originalConceptTooltip.overrideredirect(True)
            self.originalConceptLabel = ttk.Label(
                self.originalConceptTooltip, padding=4, relief="solid")
            self.originalConceptLabel.pack()
        self.originalConceptLabel.configure(text=text)
        self.originalConceptTooltip.geometry(f"+{event.x_root + 12}+{event.y_root + 12}")
        self.originalConceptTooltip.deiconify()
        self.originalConceptTooltip.lift()

    def movementItemTooltipText(self, identifier, splitDetail=False):
        lines = []
        items = loadMovementItems(self.connection, identifier) \
            if not splitDetail else []
        if items:
            lines.append(f"Items: {len(items)}")
            lines.extend(
                f"{item.concept} | {formatAmount(item.unitPriceCents)}"
                f" / {item.magnitude} | {item.units} units"
                f" | {item.supplier or 'No supplier'}"
                for item in items)
        if (identifier in self.movementConcepts
                and identifier in self.movementOriginals):
            lines.append(
                "Original bank concept: "
                f"{self.movementOriginals[identifier]}")
        return "\n".join(lines)

    def hideOriginalMovementConcept(self, event=None):
        if self.originalConceptTooltip is not None:
            self.originalConceptTooltip.withdraw()

    def postMovementCategory(self, session):
        if self.movementCategoryEdit is not session: return
        editor = session[0]
        self.movementCategoryPopup = True
        editor.tk.call("ttk::combobox::Post", editor)

    def typeMovementCategory(self, event):
        if self.movementCategoryCell is None or self.movementCategoryCell[0] is not event.widget: return
        if not event.char or not event.char.isprintable() or event.state & 0xC: return
        if self.openMovementCategory(*self.movementCategoryCell, text=event.char): return "break"

    def openMovementCategory(self, table, item, text=None):
        if not self.finishMovementAmountEdit(): return False
        if not self.finishCategoryEdit() or not self.finishMovementCategoryEdit() or not self.finishMovementConceptEdit(refresh=False): return False
        if not table.exists(item): return False
        bounds = table.bbox(item, "category")
        if not bounds: return False
        identifier, _ = self.movementItem(item)
        description = self.movementOriginals[identifier]
        initial = self.movementCategory(identifier, description)
        editor = self.movementCategoryEditors[table]
        editor.configure(values=("", *self.categoryNames))
        editor.set(initial if text is None else text)
        self.movementCategoryEdit = (
            editor, description, initial, self.connection, identifier)
        self.movementCategoryFocused = False
        self.movementCategoryPopup = False
        x, y, width, height = bounds
        editor.place(x=x, y=y, width=width, height=height)
        editor.focus_set()
        if text is None: editor.selection_range(0, "end")
        else:
            matches = self.matchingCategories(text)
            editor.configure(values=matches)
            if matches and matches[0].casefold().startswith(text.casefold()):
                editor.set(matches[0])
                editor.selection_range(len(text), "end")
                editor.icursor(len(text))
                editor.after_idle(lambda choice=matches[0]: (
                    editor.set(choice), editor.selection_range(len(text), "end"), editor.icursor(len(text))))
        return True

    def finishMovementCategoryEdit(self, event=None):
        if self.movementCategoryEdit is None: return True
        editor, description, initial, connection, identifier = self.movementCategoryEdit
        if connection is not self.connection:
            self.cancelMovementCategoryEdit()
            return True
        category = self.resolveCategoryChoice(editor.get(), initial, allowCreate=True)
        if category is None: return False
        categoryKey = self.movementConcepts.get(identifier, description)
        if category != initial and not self.applyCategoryAssignments(
                [description], category, [categoryKey]): return False
        if self.movementCategoryPopup: editor.tk.call("ttk::combobox::Unpost", editor)
        editor.place_forget()
        self.movementCategoryEdit = None
        self.movementCategoryPopup = False
        return True
