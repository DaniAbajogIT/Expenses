from tests.testSupport import prepareSourcePaths

prepareSourcePaths()

from isolateTestDesktop import isolateTestDesktop

isolateTestDesktop()

import tkinter as tk
import unittest
from decimal import Decimal
from unittest.mock import patch

from Expenses import Application
from formatAmount import formatAmount
from loadCatalogSpending import loadCatalogSpending
from manageProducts import saveProduct
from manageProjects import saveProject
from manageTickets import ensureTicket
from movementItems import Item, loadTicketItems, saveTicketItems
from openDatabase import openDatabase
from showCatalogCharts import CatalogChartView, groupCatalogRows


class TestCatalogCharts(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.connection = openDatabase(":memory:")
        self.addCleanup(self.connection.close)
        self.tileId = saveProduct(
            self.connection, "Tile", "m2", "99", "Catalog supplier")
        self.screwId = saveProduct(
            self.connection, "Screws", "units", "10", "Catalog supplier")
        self.firstTicket = ensureTicket(self.connection, None)
        self.secondTicket = ensureTicket(self.connection, None)
        saveTicketItems(self.connection, self.firstTicket, [
            Item("Tile", "m2", 250, "2", supplier="Hardware",
                 productId=self.tileId),
            Item("Screws", "units", 50, "3", supplier="Hardware",
                 productId=self.screwId)])
        saveTicketItems(self.connection, self.secondTicket, [
            Item("Tile", "m2", 125, "1", supplier="Other",
                 productId=self.tileId)])

    def testSpendingUsesSavedLineAmountsWithoutDoubleCounting(self):
        self.assertEqual(loadCatalogSpending(self.connection), (
            [("Screws", 150), ("Tile", 625)],
            [("Hardware", 650), ("Other", 125)]))
        itemIds = [
            item.identifier for item in loadTicketItems(
                self.connection, self.firstTicket)]
        self.assertEqual(loadCatalogSpending(self.connection, itemIds), (
            [("Screws", 150), ("Tile", 500)], [("Hardware", 650)]))
        self.assertEqual(loadCatalogSpending(self.connection, []), ([], []))

    def testSpendingKeepsUnlinkedProductsAndMissingSuppliers(self):
        saveTicketItems(self.connection, self.secondTicket, [
            Item("Unlisted", "units", 75, "2")])
        products, suppliers = loadCatalogSpending(self.connection)
        self.assertIn(("Unlisted", 150), products)
        self.assertIn(("No supplier", 150), suppliers)

    def testChartsDrawOneBarPerGroupAndTicketsShowBoth(self):
        for kind, expected in (
                ("Products", (2, 0)),
                ("Suppliers", (0, 2)),
                ("Tickets", (2, 2))):
            with self.subTest(kind=kind):
                chart = CatalogChartView(
                    self.root, self.connection, kind)
                with (
                        patch.object(chart.canvas, "winfo_width", return_value=800),
                        patch.object(chart.canvas, "winfo_height", return_value=220)):
                    chart.refresh()
                    chart.draw()
                self.assertEqual((
                    len(chart.canvas.find_withtag("ProductsBar")),
                    len(chart.canvas.find_withtag("SuppliersBar"))), expected)
                self.assertIn(formatAmount(775), chart.summary.get())
                bars = chart.canvas.find_withtag(
                    "ProductsBar" if kind != "Suppliers" else "SuppliersBar")
                self.assertTrue(all(
                    chart.canvas.coords(bar)[1] < chart.canvas.coords(bar)[3]
                    for bar in bars))
                chart.destroy()

    def testTicketsChartSeparatesSectionsInBothModes(self):
        chart = CatalogChartView(self.root, self.connection, "Tickets")
        chart.productRows = [(f"Product {index}", 100) for index in range(8)]
        chart.supplierRows = [("Supplier", 800)]
        with patch.object(chart.canvas, "winfo_width", return_value=800), patch.object(
                chart.canvas, "winfo_height", return_value=220):
            for stacked in (False, True):
                chart.stacked.set(stacked)
                chart.draw()
                self.assertFalse(chart.canvas.cget("yscrollcommand"))
                self.assertEqual(float(chart.canvas.cget("scrollregion").split()[3]), 220)
                divider, = chart.canvas.find_withtag("sectionDivider")
                x1, y1, x2, y2 = chart.canvas.coords(divider)
                title = next(item for item in chart.canvas.find_withtag("Suppliers")
                             if chart.canvas.type(item) == "text"
                             and chart.canvas.itemcget(item, "text") == "Spent by suppliers")
                self.assertEqual((x1, x2), (chart.canvas.coords(title)[0] - 12,) * 2)
                self.assertGreater(y1, 0)
                self.assertLess(y2, 220)
                self.assertLess(y1, y2)
                self.assertEqual(chart.canvas.itemcget(divider, "fill"), "#c7c7c7")
                self.assertGreater(x1, 400)
        for kind in ("Products", "Suppliers"):
            single = CatalogChartView(self.root, self.connection, kind)
            single.draw()
            self.assertFalse(single.canvas.find_withtag("sectionDivider"))
            single.destroy()

    def testGroupingUsesStrictPercentageAndPreservesTotals(self):
        rows = [("Large", 9000), ("Boundary", 500), ("Small", 499), ("Zero", 1)]
        grouped = groupCatalogRows(rows, Decimal("5"))
        self.assertEqual(grouped, [("Large", 9000), ("Boundary", 500), ("Varios", 500)])
        self.assertEqual(sum(amount for _, amount in grouped), sum(amount for _, amount in rows))
        self.assertEqual(groupCatalogRows(rows, Decimal("0")), rows)
        self.assertEqual(groupCatalogRows([("Zero", 0)], Decimal("10")), [("Zero", 0)])
        self.assertEqual(groupCatalogRows(
            [("Varios", 900), ("Small", 100)], Decimal("20")),
            [("Varios", 900), ("Varios (grouped)", 100)])

    def testCatalogChartsStackAndGroupWithoutChangingSourceData(self):
        for kind in ("Tickets", "Products", "Suppliers"):
            with self.subTest(kind=kind):
                chart = CatalogChartView(self.root, self.connection, kind)
                self.assertFalse(chart.stacked.get())
                self.assertFalse(chart.groupSmall.get())
                self.assertEqual(chart.smallPercentageText.get(), "3")
                with patch.object(chart.canvas, "winfo_width", return_value=800), patch.object(
                        chart.canvas, "winfo_height", return_value=220):
                    chart.refresh()
                    original = (list(chart.productRows), list(chart.supplierRows))
                    section = "Suppliers" if kind == "Suppliers" else "Products"
                    chart.stackedControl.invoke()
                    bars = chart.canvas.find_withtag(f"{section}Bar")
                    self.assertEqual(len(bars), 2)
                    coordinates = [chart.canvas.coords(bar) for bar in bars]
                    self.assertEqual(coordinates[0][0:1], coordinates[1][0:1])
                    self.assertEqual(coordinates[0][1], coordinates[1][3])
                    self.assertNotEqual(chart.canvas.itemcget(bars[0], "fill"),
                                        chart.canvas.itemcget(bars[1], "fill"))
                    chart.smallPercentageText.set("20")
                    chart.applySmallPercentage()
                    chart.groupSmallOption.invoke()
                    self.assertEqual(len(chart.canvas.find_withtag(f"{section}Bar")), 2)
                    labels = [chart.canvas.itemcget(item, "text")
                              for item in chart.canvas.find_withtag(f"{section}Legend")]
                    self.assertTrue(any("Varios" in label for label in labels))
                    self.assertEqual((chart.productRows, chart.supplierRows), original)
                chart.destroy()

    def testGroupingPercentageValidatesAndAppliesDecimalInput(self):
        chart = CatalogChartView(self.root, self.connection, "Products")
        chart.smallPercentageText.set("2,5")
        chart.applySmallPercentage()
        self.assertEqual(chart.smallPercentage, Decimal("2.5"))
        for invalid in ("-1", "101", "NaN", "word"):
            with self.subTest(invalid=invalid), patch(
                    "createChartControls.messagebox.showerror") as error:
                chart.smallPercentageText.set(invalid)
                chart.applySmallPercentage()
                error.assert_called_once()
                self.assertEqual(chart.smallPercentageText.get(), "2.5")
                self.assertEqual(chart.smallPercentage, Decimal("2.5"))

    def testGroupingAppliesInColumnsAndStackedModes(self):
        chart = CatalogChartView(self.root, self.connection, "Products")
        chart.productRows = [("Large", 9600), ("Small one", 200), ("Small two", 200)]
        with patch.object(chart.canvas, "winfo_width", return_value=800), patch.object(
                chart.canvas, "winfo_height", return_value=220):
            chart.draw()
            self.assertEqual(len(chart.canvas.find_withtag("ProductsBar")), 3)
            chart.groupSmallOption.invoke()
            self.assertEqual(len(chart.canvas.find_withtag("ProductsBar")), 2)
            labels = [chart.canvas.itemcget(item, "text")
                      for item in chart.canvas.find_withtag("Products")
                      if chart.canvas.type(item) == "text"]
            self.assertIn("Varios", labels)
            self.assertIn(formatAmount(400), labels)
            chart.stackedControl.invoke()
            self.assertEqual(len(chart.canvas.find_withtag("ProductsBar")), 2)
            labels = [chart.canvas.itemcget(item, "text")
                      for item in chart.canvas.find_withtag("ProductsLegend")]
            self.assertIn(f"Varios: {formatAmount(400)}", labels)
            chart.groupSmallOption.invoke()
            self.assertEqual(len(chart.canvas.find_withtag("ProductsBar")), 3)

    def testStackedChartHandlesZeroTotal(self):
        chart = CatalogChartView(self.root, self.connection, "Products")
        chart.productRows = [("Zero", 0)]
        with patch.object(chart.canvas, "winfo_width", return_value=800), patch.object(
                chart.canvas, "winfo_height", return_value=220):
            chart.stackedControl.invoke()
            chart.groupSmallOption.invoke()
            self.assertFalse(chart.canvas.find_withtag("ProductsBar"))
            labels = [chart.canvas.itemcget(item, "text")
                      for item in chart.canvas.find_withtag("ProductsLegend")]
            self.assertEqual(labels, [f"Zero: {formatAmount(0)}"])

    def testStackedLegendsFitColumnsAndScrollRegion(self):
        chart = CatalogChartView(self.root, self.connection, "Tickets")
        chart.productRows = [(f"{'Long product name ' * 8}{index}", 100)
                             for index in range(11)]
        chart.supplierRows = [("Supplier", 1100)]
        with patch.object(chart.canvas, "winfo_width", return_value=800), patch.object(
                chart.canvas, "winfo_height", return_value=100):
            chart.stackedControl.invoke()
            legends = chart.canvas.find_withtag("ProductsLegend")
            firstBox = chart.canvas.bbox(legends[0])
            nextColumnBox = chart.canvas.bbox(legends[2])
            supplierBox = chart.canvas.bbox(chart.canvas.find_withtag("SuppliersLegend")[0])
            scrollRight = float(chart.canvas.cget("scrollregion").split()[2])
            self.assertLess(firstBox[2], nextColumnBox[0])
            self.assertLess(chart.canvas.bbox(legends[-1])[2], supplierBox[0])
            self.assertLessEqual(supplierBox[2], scrollRight)
            bars = chart.canvas.find_withtag("ProductsBar")
            self.assertNotEqual(chart.canvas.itemcget(bars[0], "fill"),
                                chart.canvas.itemcget(bars[10], "fill"))

    def testCatalogTabsSynchronizeInBothDirectionsWithBlueMarkers(self):
        app = Application(self.root, self.connection)
        self.root.update()
        for frame, view, chart in app.catalogChartViews:
            with self.subTest(kind=chart.kind):
                app.tabs.select(app.listFrame)
                self.root.update()
                app.tabs.select(frame)
                self.root.update()
                self.assertEqual(app.monthlyTabs.select(), str(chart))
                self.assertIn(
                    str(app.catalogTabMarker),
                    self.root.tk.splitlist(app.monthlyTabs.tab(chart, "image")))
                self.assertIn(
                    str(app.catalogTabMarker),
                    self.root.tk.splitlist(app.tabs.tab(frame, "image")))
                app.monthlyTabs.select(app.monthlyChart)
                app.tabs.select(app.listFrame)
                self.root.update()
                app.monthlyTabs.select(chart)
                self.root.update()
                self.assertEqual(app.tabs.select(), str(frame))

    def testProjectChartsAppearBeforeCatalogChartsWhenOpenedAndRestored(self):
        first = saveProject(self.connection, "Roof")
        second = saveProject(self.connection, "Kitchen")
        app = Application(self.root, self.connection)
        app.openProjectMaterial(first, activate=False)
        app.openProjectMaterial(second, activate=False)
        app.openProjectMaterial(first, activate=False)
        def chartNames(application):
            return [application.monthlyTabs.tab(tab, "text")
                    for tab in application.monthlyTabs.tabs()]
        self.assertEqual(chartNames(app), [
            "General", "Expenses", "Projects", "Roof", "Kitchen",
            "Tickets", "Products", "Suppliers"])
        restored = Application(self.root, self.connection)
        self.assertEqual(chartNames(restored), chartNames(app))
        restored.closeProjectMaterial(first)
        restored.openProjectMaterial(first, activate=False)
        self.assertEqual(chartNames(restored), [
            "General", "Expenses", "Projects", "Kitchen", "Roof",
            "Tickets", "Products", "Suppliers"])

    def testTicketsChartFollowsSelectedTicketAndActiveChartsRefresh(self):
        app = Application(self.root, self.connection)
        app.tabs.select(app.ticketsFrame)
        self.root.update()
        app.ticketsView.selectTicketRecord(self.firstTicket)
        self.root.update()
        chart = app.catalogCharts["Tickets"]
        self.assertEqual(chart.productRows, [("Screws", 150), ("Tile", 500)])
        self.assertEqual(chart.supplierRows, [("Hardware", 650)])
        app.ticketsView.selectTicketRecord(self.secondTicket)
        self.root.update()
        self.assertEqual(chart.productRows, [("Tile", 125)])
        self.assertEqual(chart.supplierRows, [("Other", 125)])
        saveTicketItems(self.connection, self.secondTicket, [])
        app.refresh()
        self.assertEqual(chart.productRows, [])
        self.assertEqual(chart.supplierRows, [])
        self.assertFalse(chart.canvas.find_withtag("ProductsBar"))
        self.assertFalse(chart.canvas.find_withtag("SuppliersBar"))
        app.tabs.select(app.productsFrame)
        self.root.update()
        saveTicketItems(self.connection, self.firstTicket, [
            Item("Tile", "m2", 250, "1", supplier="Hardware",
                 productId=self.tileId)])
        app.refresh()
        self.assertEqual(
            app.catalogCharts["Products"].productRows,
            [("Tile", 250)])

    def testTicketsTabAlwaysShowsAllTickets(self):
        app = Application(self.root, self.connection)
        app.tabs.select(app.ticketsFrame)
        self.root.update()
        app.ticketsView.selectTicketRecord(self.firstTicket)
        self.assertFalse(app.ticketsView.ticketAllMovements)
        app.tabs.select(app.productsFrame)
        self.root.update()
        app.tabs.select(app.ticketsFrame)
        self.root.update()
        self.assertTrue(app.ticketsView.ticketAllMovements)
        self.assertCountEqual(
            app.ticketsView.scopeTicketIds,
            [self.firstTicket, self.secondTicket])

    def testTicketsChartFollowsVisibleAndSelectedItems(self):
        emptyTicket = ensureTicket(self.connection, None)
        app = Application(self.root, self.connection)
        app.tabs.select(app.ticketsFrame)
        self.root.update()
        view = app.ticketsView
        view.showAllMovementTickets()
        self.root.update()
        chart = app.catalogCharts["Tickets"]
        self.assertEqual(chart.productRows, [("Screws", 150), ("Tile", 625)])
        rows = {item.identifier: str(index) for index, item in enumerate(view.items)}
        firstItems = loadTicketItems(self.connection, self.firstTicket)
        view.table.selection_set(rows[firstItems[0].identifier])
        self.root.update()
        self.assertEqual(chart.productRows, [("Tile", 500)])
        self.assertEqual(chart.supplierRows, [("Hardware", 500)])
        view.table.selection_add(rows[firstItems[1].identifier])
        self.root.update()
        self.assertEqual(chart.productRows, [("Screws", 150), ("Tile", 500)])
        view.table.selection_remove(*view.table.selection())
        view.tableFilter.setColumnFilter("supplier", {"Other"})
        self.root.update()
        self.assertEqual(chart.productRows, [("Tile", 125)])
        self.assertEqual(chart.supplierRows, [("Other", 125)])
        visibleRow = next(row for row in view.table.get_children() if view.isEditableItem(row) and row != "__new")
        view.table.selection_set(visibleRow)
        view.tableFilter.setColumnFilter("supplier", {"Hardware"})
        self.root.update()
        self.assertEqual(chart.productRows, [("Screws", 150), ("Tile", 500)])
        view.tableFilter.setColumnFilter("supplier", {"Missing"})
        self.root.update()
        self.assertEqual((chart.productRows, chart.supplierRows), ([], []))
        view.tableFilter.setColumnFilter("supplier", None)
        self.root.update()
        view.table.selection_set(f"ticket:{emptyTicket}")
        self.root.update()
        self.assertEqual((chart.productRows, chart.supplierRows), ([], []))
        view.table.selection_remove(*view.table.selection())
        self.root.update()
        self.assertEqual(chart.productRows, [("Screws", 150), ("Tile", 625)])

    def testTicketsChartRefreshesAfterSelectedItemEditAndDeletion(self):
        app = Application(self.root, self.connection)
        app.tabs.select(app.ticketsFrame)
        self.root.update()
        view = app.ticketsView
        view.selectTicketRecord(self.firstTicket)
        self.root.update()
        view.table.selection_set("0")
        self.root.update()
        chart = app.catalogCharts["Tickets"]
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)):
            view.startItemEdit("0", "units")
        view.editor.delete(0, "end")
        view.editor.insert(0, "4")
        self.assertTrue(view.finishItemEdit())
        self.assertEqual(chart.productRows, [("Tile", 1000)])
        self.root.update()
        self.assertEqual(chart.productRows, [("Screws", 150), ("Tile", 1000)])
        view.table.selection_set("0")
        self.root.update()
        with patch("showTickets.messagebox.askyesno", return_value=True):
            view.deleteItems()
        self.root.update()
        self.assertEqual(chart.productRows, [("Screws", 150)])
        self.assertEqual(chart.supplierRows, [("Hardware", 150)])

    def testChartBarsAndLegendsHandleSingleAndDoubleClicks(self):
        for kind, section in (("Tickets", "Products"), ("Tickets", "Suppliers"),
                              ("Products", "Products"), ("Suppliers", "Suppliers")):
            for stacked in (False, True):
                with self.subTest(kind=kind, section=section, stacked=stacked):
                    window = tk.Toplevel(self.root)
                    window.geometry("1200x500+0+0")
                    selected, opened = [], []
                    chart = CatalogChartView(
                        window, self.connection, kind,
                        onSelect=lambda *args: selected.append(args),
                        onOpenItems=lambda *args: opened.append(args))
                    chart.pack(fill="both", expand=True)
                    chart.stacked.set(stacked)
                    chart.refresh()
                    window.update()
                    entries = chart.productEntries if section == "Products" else chart.supplierEntries
                    name, _, itemIds, reference = entries[0]
                    tag = f"{section}Item0"

                    def click(item, count, timestamp):
                        left, top, right, bottom = chart.canvas.bbox(item)
                        x, y = (left + right) // 2, (top + bottom) // 2
                        chart.canvas.event_generate("<Motion>", x=x, y=y)
                        for index in range(count):
                            chart.canvas.event_generate("<ButtonPress-1>", x=x, y=y, time=timestamp + index * 30)
                            chart.canvas.event_generate("<ButtonRelease-1>", x=x, y=y, time=timestamp + index * 30 + 10)
                        window.update()

                    bar = next(item for item in chart.canvas.find_withtag(tag)
                               if f"{section}Bar" in chart.canvas.gettags(item))
                    left, top, right, bottom = chart.canvas.bbox(bar)
                    chart.canvas.event_generate(
                        "<Enter>",
                        x=(left + right) // 2,
                        y=(top + bottom) // 2)
                    window.update()
                    self.assertIn(
                        name, chart.canvas.chartTooltipLabel.cget("text"))
                    click(bar, 1, 1000)
                    window.after(550, window.quit)
                    window.mainloop()
                    self.assertEqual(selected, [(section, reference, name, itemIds)])
                    selected.clear()
                    target = (next(item for item in chart.canvas.find_withtag(tag)
                                   if f"{section}Legend" in chart.canvas.gettags(item))
                              if stacked else bar)
                    click(target, 2, 2000)
                    window.after(550, window.quit)
                    window.mainloop()
                    self.assertEqual(opened, [(section, name, itemIds)])
                    self.assertEqual(selected, [])
                    window.destroy()

    def testChartScopePreservesHiddenItemsWhenEditingAndDeleting(self):
        app = Application(self.root, self.connection)
        view = app.ticketsView
        firstItems = loadTicketItems(self.connection, self.firstTicket)
        self.assertTrue(view.showChartItems("Products: Tile", [firstItems[0].identifier]))
        self.assertEqual([item.concept for item in view.items], ["Tile"])
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)):
            view.startItemEdit("0", "units")
        view.editor.delete(0, "end")
        view.editor.insert(0, "4")
        self.assertTrue(view.finishItemEdit())
        saved = loadTicketItems(self.connection, self.firstTicket)
        self.assertCountEqual([(item.concept, item.units) for item in saved],
                              [("Screws", "3"), ("Tile", "4")])
        view.refresh()
        self.assertEqual([item.concept for item in view.items], ["Tile"])
        view.table.selection_set("0")
        with patch("showTickets.messagebox.askyesno", return_value=True):
            view.deleteItems()
        self.assertEqual([item.concept for item in loadTicketItems(
            self.connection, self.firstTicket)], ["Screws"])
        view.showAllMovementTickets()
        self.assertIsNone(view.ticketChartScope)
        self.assertEqual({item.concept for item in view.items}, {"Screws", "Tile"})

    def testChartScopeNewItemAndInvalidEdit(self):
        app = Application(self.root, self.connection)
        view = app.ticketsView
        tile = loadTicketItems(self.connection, self.firstTicket)[0]
        view.showChartItems("Products: Tile", [tile.identifier])
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)):
            view.startItemEdit("__new", "product")
        view.editor.delete(0, "end")
        view.editor.insert(0, "Screws")
        self.assertTrue(view.finishItemEdit())
        self.assertEqual(len(view.ticketChartScope[1]), 2)
        view.refresh()
        self.assertCountEqual([item.concept for item in view.items], ["Tile", "Screws"])
        self.assertCountEqual([item.concept for item in loadTicketItems(
            self.connection, self.firstTicket)], ["Tile", "Screws", "Screws"])
        with patch.object(view.table, "bbox", return_value=(0, 0, 180, 22)):
            view.startItemEdit("0", "units")
        view.editor.delete(0, "end")
        view.editor.insert(0, "invalid")
        with patch("showTickets.messagebox.showerror") as error:
            self.assertFalse(view.showChartItems("Other", []))
        error.assert_called_once()
        self.assertEqual(view.ticketChartScope[0], "Products: Tile")
        self.assertIsNotNone(view.editor)
        view.cancelItemEdit()
        view.selectTicketRecord(self.secondTicket)
        self.assertIsNone(view.ticketChartScope)
        self.assertEqual([item.concept for item in view.items], ["Tile"])

    def testMissingSupplierDoesNotSelectAConflictingCatalogSupplier(self):
        from manageSuppliers import saveSupplier
        supplierId = saveSupplier(self.connection, "No supplier")
        saveTicketItems(self.connection, self.secondTicket, [
            Item("Unlisted", "units", 75, "1"),
            Item("Other unlisted", "units", 25, "1", supplier="No supplier")])
        products, suppliers = loadCatalogSpending(self.connection, includeItems=True)
        entry = next(row for row in suppliers if row[0] == "No supplier")
        self.assertEqual(entry[1], 100)
        self.assertEqual(len(entry[2]), 2)
        self.assertIsNone(entry[3])
        self.assertTrue(any(row[0] == "Unlisted" and row[3] is None for row in products))
        self.assertIsNotNone(supplierId)

    def testGroupedChartCarriesAllAndOnlyItsItemIds(self):
        chart = CatalogChartView(self.root, self.connection, "Products")
        chart.refresh()
        entries = chart.groupEntries(chart.productEntries)
        self.assertEqual(entries, chart.productEntries)
        chart.smallPercentage = Decimal("40")
        entries = chart.groupEntries(chart.productEntries)
        grouped = next(row for row in entries if row[0] == "Varios")
        screws = next(row for row in chart.productEntries if row[0] == "Screws")
        self.assertEqual(grouped[2], screws[2])
        self.assertIsNone(grouped[3])

    def testDoubleClickFromTicketsChartOpensOnlyDisplayedItems(self):
        window = tk.Toplevel(self.root)
        self.addCleanup(window.destroy)
        window.geometry("1400x800+0+0")
        app = Application(window, self.connection)
        app.tabs.select(app.ticketsFrame)
        window.update()
        view = app.ticketsView
        view.selectTicketRecord(self.firstTicket)
        window.update()
        chart = app.catalogCharts["Tickets"]
        index = next(index for index, row in enumerate(chart.productEntries) if row[0] == "Tile")
        bar = next(item for item in chart.canvas.find_withtag(f"ProductsItem{index}")
                   if "ProductsBar" in chart.canvas.gettags(item))
        left, top, right, bottom = chart.canvas.coords(bar)
        x, y = int((left + right) / 2), int((top + bottom) / 2)
        chart.canvas.event_generate("<Motion>", x=x, y=y)
        for timestamp in (1000, 1030):
            chart.canvas.event_generate("<ButtonPress-1>", x=x, y=y, time=timestamp)
            chart.canvas.event_generate("<ButtonRelease-1>", x=x, y=y, time=timestamp + 10)
        window.update()
        self.assertEqual(app.tabs.select(), str(app.ticketsFrame))
        self.assertEqual([item.concept for item in view.items], ["Tile"])
        self.assertEqual(view.ticketChartScope[1], frozenset(
            [loadTicketItems(self.connection, self.firstTicket)[0].identifier]))
        window.after(550, window.quit)
        window.mainloop()
        self.assertEqual(app.tabs.select(), str(app.ticketsFrame))

    def testSingleClickSelectsMatchingCatalogRecord(self):
        from manageSuppliers import saveSupplier
        supplierId = saveSupplier(self.connection, "Hardware")
        for kind, name, identifier in (("Products", "Tile", self.tileId),
                                       ("Suppliers", "Hardware", supplierId)):
            with self.subTest(kind=kind):
                window = tk.Toplevel(self.root)
                window.geometry("1400x800+0+0")
                app = Application(window, self.connection)
                chart = app.catalogCharts[kind]
                app.monthlyTabs.select(chart)
                window.update()
                entries = chart.productEntries if kind == "Products" else chart.supplierEntries
                index = next(index for index, row in enumerate(entries) if row[0] == name)
                bar = next(item for item in chart.canvas.find_withtag(f"{kind}Item{index}")
                           if f"{kind}Bar" in chart.canvas.gettags(item))
                left, top, right, bottom = chart.canvas.coords(bar)
                x, y = int((left + right) / 2), int((top + bottom) / 2)
                chart.canvas.event_generate("<Motion>", x=x, y=y)
                chart.canvas.event_generate("<ButtonPress-1>", x=x, y=y, time=1000)
                chart.canvas.event_generate("<ButtonRelease-1>", x=x, y=y, time=1010)
                window.after(550, window.quit)
                window.mainloop()
                window.update()
                view = app.productsView if kind == "Products" else app.suppliersView
                self.assertEqual(view.table.selection(), (str(identifier),))
                window.destroy()

    def testRedrawCancelsPendingChartAction(self):
        window = tk.Toplevel(self.root)
        window.geometry("800x400+0+0")
        selected = []
        chart = CatalogChartView(
            window, self.connection, "Products",
            onSelect=lambda *args: selected.append(args), onOpenItems=lambda *args: None)
        chart.pack(fill="both", expand=True)
        chart.refresh()
        window.update()
        bar = chart.canvas.find_withtag("ProductsBar")[0]
        left, top, right, bottom = chart.canvas.coords(bar)
        x, y = int((left + right) / 2), int((top + bottom) / 2)
        chart.canvas.event_generate("<Motion>", x=x, y=y)
        chart.canvas.event_generate("<ButtonPress-1>", x=x, y=y)
        chart.canvas.event_generate("<ButtonRelease-1>", x=x, y=y)
        chart.draw()
        window.after(550, window.quit)
        window.mainloop()
        self.assertEqual(selected, [])
        window.destroy()


if __name__ == "__main__":
    unittest.main()
