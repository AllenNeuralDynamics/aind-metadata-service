"""Tests stop-gap fixes for known procedures data problems"""

import unittest

from aind_metadata_service_server.mappers.procedures_edge_cases import (
    DUPLICATE_NSB_SUBJECTS,
    skip_duplicate_nsb_rows,
)


class TestSkipDuplicateNsbRows(unittest.TestCase):
    """Tests for skip_duplicate_nsb_rows"""

    def test_skips_listed_subjects(self):
        """Tests listed subjects' rows are dropped from that list only"""
        rows = ["row"]
        for source, subjects in DUPLICATE_NSB_SUBJECTS.items():
            for subject_id in subjects:
                with self.assertLogs(level="INFO"):
                    self.assertEqual(
                        [], skip_duplicate_nsb_rows(source, subject_id, rows)
                    )
        self.assertEqual(
            rows, skip_duplicate_nsb_rows("NSB2023", "661790", rows)
        )
        self.assertEqual(
            rows, skip_duplicate_nsb_rows("NSBPresent", "758901", rows)
        )

    def test_keeps_other_subjects(self):
        """Tests other subjects' rows are returned unchanged"""
        rows = ["row"]
        self.assertIs(rows, skip_duplicate_nsb_rows("NSB2019", "115977", rows))
        self.assertEqual([], skip_duplicate_nsb_rows("NSB2019", "661790", []))


if __name__ == "__main__":
    unittest.main()
