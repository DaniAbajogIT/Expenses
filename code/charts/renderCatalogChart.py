class CatalogChartViewRendercatalogchart:
    def draw(self, event=None):
        cancelChartActions(self.canvas)
        self.canvas.delete("all")
        viewportWidth = max(self.canvas.winfo_width(), 1)
        height = max(self.canvas.winfo_height(), 1)
        sections = []
        if self.kind in ("Tickets", "Products"):
            sections.append(("Products", self.getEntries(self.productRows, self.productEntries)))
        if self.kind in ("Tickets", "Suppliers"):
            sections.append(("Suppliers", self.getEntries(self.supplierRows, self.supplierEntries)))
        if self.groupSmall.get():
            sections = [(title, self.groupEntries(rows))
                        for title, rows in sections]
        legendRows = max(1, (height - 48) // 24)
        legendWidths = [
            max(220, max((self.legendFont.measure(f"{name}: {formatAmount(amount)}") + 28
                          for name, amount, _, _ in rows), default=0))
            for title, rows in sections] if self.stacked.get() else [0] * len(sections)
        widths = [
            max(viewportWidth / len(sections),
                100 + ((len(rows) + legendRows - 1) // legendRows) * legendWidth
                if self.stacked.get() else max(1, len(rows)) * max(
                    140, max((self.legendFont.measure(name) + 16 for name, _, _, _ in rows), default=0)) + 24)
            for (title, rows), legendWidth in zip(sections, legendWidths)]
        left = 0
        for index, ((title, rows), width, legendWidth) in enumerate(zip(sections, widths, legendWidths)):
            if index:
                margin = min(16, height / 4)
                self.canvas.create_line(left, margin, left, height - margin,
                                        fill="#c7c7c7", tags=("sectionDivider",))
            if self.stacked.get():
                self.drawStackedSection(title, rows, left, width, height, legendRows, legendWidth)
            else:
                self.drawSection(title, rows, left, width, height)
            left += width
        self.canvas.configure(scrollregion=(0, 0, left, height))

    def getEntries(self, rows, entries):
        if [(name, amount) for name, amount, _, _ in entries] == rows: return entries
        return [(name, amount, (), None) for name, amount in rows]

    def groupEntries(self, rows):
        retained, small = splitSmallRows(rows, self.smallPercentage)
        if small:
            retained.append((groupedLabel(rows), sum(row[1] for row in small),
                             tuple(identifier for row in small for identifier in row[2]), None))
        return retained

    def bindEntry(self, tag, title, name, itemIds, reference):
        if not itemIds or self.onOpenItems is None: return
        openItems = lambda: self.onOpenItems(title, name, itemIds)
        select = ((lambda: self.onSelect(title, reference, name, itemIds))
                  if self.onSelect is not None else openItems)
        bindChartActions(self.canvas, tag, select, openItems)

    def drawSection(self, title, rows, left, width, height):
        self.canvas.create_text(
            left + 12, 8, text=f"Spent by {title.lower()}", anchor="nw",
            font=("TkDefaultFont", 10, "bold"), tags=(title,))
        if not rows:
            self.canvas.create_text(
                left + width / 2, max(52, height / 2),
                text="No ticket items to show.", tags=(title,))
            return
        maximum = max((amount for name, amount, _, _ in rows), default=0) or 1
        top = 48
        bottom = max(top + 20, height - 52)
        groupWidth = (width - 24) / len(rows)
        barWidth = min(44, groupWidth / 3)
        for index, (name, amount, itemIds, reference) in enumerate(rows):
            tag = f"{title}Item{index}"
            center = left + 12 + (index + 0.5) * groupWidth
            barTop = bottom - (bottom - top) * amount / maximum
            self.canvas.create_rectangle(
                center - barWidth / 2, barTop,
                center + barWidth / 2, bottom,
                fill="#7aa6d8", outline="", tags=(title, f"{title}Bar", tag))
            self.canvas.create_text(
                center, barTop - 3, text=formatAmount(amount),
                anchor="s", font=("TkDefaultFont", 7), tags=(title, tag))
            self.canvas.create_text(
                center, bottom + 9, text=name, width=groupWidth - 8,
                anchor="n", tags=(title, tag))
            self.bindEntry(tag, title, name, itemIds, reference)
            bindChartTooltip(
                self.canvas, tag,
                f"{name}\n{title}: {formatAmount(amount)}")

    def drawStackedSection(self, title, rows, left, width, height, legendRows, legendWidth):
        self.canvas.create_text(
            left + 12, 8, text=f"Spent by {title.lower()}", anchor="nw",
            font=("TkDefaultFont", 10, "bold"), tags=(title,))
        if not rows:
            self.canvas.create_text(
                left + width / 2, max(52, height / 2),
                text="No ticket items to show.", tags=(title,))
            return
        total = sum(amount for _, amount, _, _ in rows)
        top = 48
        bottom = max(top + 20, height - 20)
        accumulated = 0
        for index, (name, amount, itemIds, reference) in enumerate(rows):
            tag = f"{title}Item{index}"
            color = categoryColor(index)
            if total and amount:
                segmentBottom = bottom - (bottom - top) * accumulated / total
                accumulated += amount
                segmentTop = bottom - (bottom - top) * accumulated / total
                self.canvas.create_rectangle(
                    left + 24, segmentTop, left + 68, segmentBottom,
                    fill=color, outline="", tags=(title, f"{title}Bar", tag))
            legendX = left + 100 + (index // legendRows) * legendWidth
            legendY = 48 + (index % legendRows) * 24
            self.canvas.create_rectangle(
                legendX, legendY, legendX + 12, legendY + 12,
                fill=color, outline="", tags=(title, tag))
            self.canvas.create_text(
                legendX + 17, legendY + 6, anchor="w",
                text=f"{name}: {formatAmount(amount)}",
                tags=(title, f"{title}Legend", tag))
            self.bindEntry(tag, title, name, itemIds, reference)
            bindChartTooltip(
                self.canvas, tag,
                f"{name}\nSpent: {formatAmount(amount)}"
                f"\nShare: {amount * 100 / total:.1f}%"
                if total else f"{name}\nSpent: {formatAmount(amount)}")
        self.canvas.create_text(
            left + 46, top - 4, text=formatAmount(total), anchor="s",
            font=("TkDefaultFont", 7), tags=(title,))
