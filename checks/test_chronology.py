import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".agents/skills/term-history/scripts"))
from term_history import chronology


class ChronologyTests(unittest.TestCase):
    def test_earliest_applies_after_overlap_and_preserves_undated_ids(self):
        rows = [dict(id=key, date=date, title="Example", status="verified", url="")
                for key, date in [("Z", "2024-02"), ("Y", "2024-02"), ("X", None), ("A", "2023")]]
        result = chronology(rows, "2024-02-29", earliest=1)
        self.assertEqual([row["id"] for row in result["evidence"]], ["Y"])
        self.assertEqual(result["undated_ids"], ["X"])
        self.assertEqual(len(chronology(rows)["evidence"]), 3)

    def test_invalid_limit_and_invalid_late_dates_are_rejected(self):
        with self.assertRaises(ValueError):
            chronology([], earliest=0)
        with self.assertRaises(ValueError):
            chronology([dict(id="Y", date="2023-02-29")], earliest=1)
