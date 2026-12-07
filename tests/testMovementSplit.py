from tests.testSupport import prepareSourcePaths

prepareSourcePaths()

import unittest

from prepareDatabaseSplit import childWithinDays, matchSplitMovements


class TestMovementSplit(unittest.TestCase):
    def movement(self, identifier, movementDate, description, cents=10000):
        return (identifier, movementDate, "Gasto", description, cents, "")

    def testAllChildLinesRemainVisibleWithoutParents(self):
        children = [
            self.movement(10, "2026-01-05", "A"),
            self.movement(11, "2026-01-15", "B"),
        ]
        result = matchSplitMovements([], children)
        self.assertEqual([row[0] for row in result], [None, None])
        self.assertEqual([row[2] for row in result], ["A", "B"])

    def testOneParentOnlyAcceptsSameOrLaterChildRows(self):
        parent = self.movement(1, "2026-01-10", "Transfer", 20000)
        children = [
            self.movement(10, "2026-01-09", "Before"),
            self.movement(11, "2026-01-10", "Same day"),
            self.movement(12, "2026-01-20", "After"),
        ]
        result = matchSplitMovements([parent], children, [parent])
        self.assertEqual(
            [(row[0][0] if row[0] else None, row[2]) for row in result],
            [(1, "Same day"), (1, "After"), (None, "Before")])

    def testUnselectedNextParentClosesTheSplitWindow(self):
        first = self.movement(1, "2026-01-01", "First", 20000)
        second = self.movement(2, "2026-02-01", "Second", 20000)
        children = [
            self.movement(10, "2026-01-10", "January"),
            self.movement(11, "2026-02-10", "February"),
        ]
        result = matchSplitMovements([first], children, [first, second])
        self.assertEqual(
            [(row[0][0] if row[0] else None, row[2]) for row in result],
            [(1, "January"), (None, "February")])

    def testEachSelectedParentReceivesItsOwnChildRows(self):
        first = self.movement(1, "2026-01-01", "First", 20000)
        second = self.movement(2, "2026-02-01", "Second", 20000)
        third = self.movement(3, "2026-03-01", "Third", 20000)
        children = [
            self.movement(10, "2026-01-10", "January"),
            self.movement(11, "2026-02-10", "February"),
            self.movement(12, "2026-03-10", "March"),
        ]
        result = matchSplitMovements(
            [first, second, third], children, [first, second, third])
        self.assertEqual(
            [(row[0][0], row[2]) for row in result],
            [(1, "January"), (2, "February"), (3, "March")])

    def testChartChildWindowUsesThirtyRollingDays(self):
        self.assertTrue(
            childWithinDays("2026-01-10", "2026-01-10"))
        self.assertTrue(
            childWithinDays("2026-01-10", "2026-02-09"))
        self.assertFalse(
            childWithinDays("2026-01-10", "2026-02-10"))
        self.assertFalse(
            childWithinDays("2026-01-10", "2026-01-09"))


if __name__ == "__main__":
    unittest.main()
