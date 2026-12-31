import unittest
from datetime import date

from src.gymchallenge.cycle_rules import score_day_in_cycle

class TestCycleRules(unittest.TestCase):
    def test_score_day_in_cycle_inclusive(self):
        start = date(2026, 3, 1)
        end = date(2026, 3, 2)

        self.assertTrue(score_day_in_cycle(date(2026, 3, 1), start, end))
        self.assertTrue(score_day_in_cycle(date(2026, 3, 2), start, end))
        self.assertFalse(score_day_in_cycle(date(2026, 2, 28), start, end))
        self.assertFalse(score_day_in_cycle(date(2026, 3, 3), start, end))

if __name__ == "__main__":
    unittest.main()
