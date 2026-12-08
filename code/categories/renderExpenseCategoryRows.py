from showExpenseCategories import categoryLabel, drawMonthCheck


class RenderExpenseCategoryRowsMixin:
    def drawCheeseChart(self, rows, categories):
        self.axis.configure(width=1)
        width = max(self.chart.winfo_width(), len(rows) * 150 + 10)
        height = max(self.chart.winfo_height(), 1)
        self.chart.configure(scrollregion=(0, 0, width, height))
        groupWidth = (width - 10) / len(rows) if rows else 0
        self.chartGroupWidth = groupWidth
        self.axisRange = (0, len(rows))
        if not rows:
            self.chart.create_text(
                width // 2, height // 2,
                text=self.error or "No expenses.")
            return
        radius = max(10, min(
            58, (height - 72) / 2,
            groupWidth / 2 - 12))
        centerY = 12 + radius
        for index, (month, values) in enumerate(rows):
            centerX = (index + 0.5) * groupWidth
            slices = [
                (category, values.get(category, 0))
                for category in categories
                if values.get(category, 0) != 0]
            total = sum(abs(value) for _, value in slices)
            start = 90
            for categoryIndex, (category, value) in enumerate(
                    slices):
                extent = (
                    -360 * abs(value) / total if total else 0)
                item = self.chart.create_arc(
                    centerX - radius, centerY - radius,
                    centerX + radius, centerY + radius,
                    start=start, extent=extent,
                    fill=self.color(
                        category, categories.index(category)),
                    outline="white",
                    tags=(
                        "category-bar", f"month:{month}",
                        "cheese-slice"))
                self.barDetails[item] = (
                    categoryLabel(
                        category, categories),
                    value, month, category)
                start += extent
            if not total:
                self.chart.create_oval(
                    centerX - radius, centerY - radius,
                    centerX + radius, centerY + radius,
                    outline="#cccccc")
            self.chart.create_text(
                centerX, centerY + radius + 6,
                text=month, anchor="n",
                tags=(f"month:{month}",))
            drawMonthCheck(
                self.chart, centerX,
                centerY + radius + 27,
                month, self.selectedMonths)

    def drawExpenseCategoryRows(
            self, rows, categories, segments, stacked, barWidth,
            slotWidth, groupWidth, top, bottom, maximum, minimum,
            budgetSummaries=None):
        budgetSummaries = budgetSummaries or {}
        for index, (month, values) in enumerate(rows):
            ordered = segments[month]
            contentWidth = barWidth if stacked else slotWidth * len(ordered)
            x = index * groupWidth + (groupWidth - contentWidth) / 2
            cumulative = 0
            stackLabels = []
            budgetOutlines = []
            span = maximum - minimum or 1
            def verticalPosition(value):
                if (self.supercategoryMode.get()
                        or self.categoryViewMode.get() == "saved"):
                    value = max(minimum, min(maximum, value))
                return bottom - (
                    bottom - top) * (value - minimum) / span
            zero = verticalPosition(0)
            for position, (categoryIndex, category) in enumerate(ordered):
                value = values.get(category, 0)
                budget = self.categoryBudget(month, category) if self.showBudget.get() else None
                if (not self.supercategoryMode.get()
                        and category != "Saved"
                        and value <= 0
                        and (budget is None or budget <= 0)):
                    continue
                barX = x if stacked else x + position * slotWidth
                lower = (
                    verticalPosition(cumulative)
                    if stacked else zero)
                if budget is not None and budget > 0:
                    budgetHeight = float(min(
                        cumulative + budget if stacked else budget,
                        maximum))
                    budgetTop = verticalPosition(budgetHeight)
                    budgetOutlines.append((barX, budgetTop, lower, categoryIndex, category, value))
                if category == "Saved" and stacked:
                    lower = zero
                    upper = verticalPosition(value)
                else:
                    cumulative += value
                    upper = verticalPosition(
                        cumulative if stacked else value)
                if category == "Saved" and value < 0:
                    upper = max(upper, lower + 6)
                bar = self.chart.create_rectangle(
                    barX, min(upper, lower),
                    barX + barWidth, max(upper, lower),
                    fill=self.color(category, categoryIndex),
                    outline="", tags=(
                        "category-bar", f"month:{month}",
                        "axis-clipped"
                        if ((cumulative if stacked else value) > maximum
                            or (cumulative if stacked else value) < minimum)
                        else "axis-visible"))
                self.barDetails[bar] = (categoryLabel(category, categories), value, month, category)
                if category == "Saved" and value < 0:
                    self.chart.addtag_withtag("saved-negative", bar)
                label = self.chartAmountText(
                    value, month, category)
                segmentHeight = abs(lower - upper)
                labelFont = next((candidate for candidate in self.labelFonts
                                  if segmentHeight >= candidate.metrics("linespace")
                                  and barWidth >= candidate.measure(label) + 2), None)
                if labelFont is None or segmentHeight <= 0: continue
                y = (upper + lower) / 2
                if stacked:
                    stackLabels.append((label, y, bar, labelFont))
                else:
                    text = self.chart.create_text(barX + barWidth / 2, y, text=label, font=labelFont,
                                                  fill="white", tags=("category-value", "value-inside", f"month:{month}"))
                    self.barDetails[text] = self.barDetails[bar]
            for barX, budgetTop, lower, categoryIndex, category, value in budgetOutlines:
                color = self.color(category, categoryIndex)
                red, green, blue = (component // 257 for component in self.chart.winfo_rgb(color))
                if min(red, green, blue) > 225:
                    red, green, blue = (int(component * 0.8) for component in (red, green, blue))
                else:
                    red, green, blue = (int(component + (255 - component) * 0.15) for component in (red, green, blue))
                self.chart.create_rectangle(
                    barX, budgetTop, barX + barWidth, lower,
                    fill="", outline="white", width=3, tags=("budget-halo", f"month:{month}"))
                outline = self.chart.create_rectangle(
                    barX, budgetTop, barX + barWidth, lower,
                    fill="", outline=f"#{red:02x}{green:02x}{blue:02x}", width=1,
                    tags=("budget-outline", f"month:{month}"))
                self.barDetails[outline] = (categoryLabel(category, categories), value, month, category)
            if stacked:
                for label, y, bar, labelFont in stackLabels:
                    text = self.chart.create_text(x + barWidth / 2, y, text=label, font=labelFont,
                                                  fill="white", tags=("category-value", "value-inside", f"month:{month}"))
                    self.barDetails[text] = self.barDetails[bar]
            self.chart.create_text((index + 0.5) * groupWidth, bottom + 5, text=month, anchor="n", tags=(f"month:{month}",))
            percentage = budgetSummaries.get(month, (0, 0, None))[2]
            if percentage is not None:
                self.chart.create_text(
                    (index + 0.5) * groupWidth, top - 3,
                    text=f"{percentage}%", anchor="s",
                    tags=("budget-percentage", f"month:{month}"))
            drawMonthCheck(self.chart, (index + 0.5) * groupWidth, bottom + 26, month, self.selectedMonths)
            self.chart.tag_raise("saved-negative")
