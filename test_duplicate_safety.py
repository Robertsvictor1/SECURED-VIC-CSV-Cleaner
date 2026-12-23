import csv
import tempfile
import unittest
from pathlib import Path

from cleaner import clean_csv


class DuplicateSafetyTests(unittest.TestCase):

    def test_duplicates_preserved_without_approval(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            source = folder / "input.csv"
            output = folder / "output.csv"
            report_path = folder / "report.json"

            source.write_text(
                "Name,Email\n"
                "Alice,alice@example.com\n"
                "Alice,alice@example.com\n",
                encoding="utf-8"
            )

            report = clean_csv(
                source,
                output,
                report_path,
                dedupe_on=["Name", "Email"]
            )

            with output.open(
                encoding="utf-8-sig",
                newline=""
            ) as file:
                rows = list(csv.DictReader(file))

            self.assertEqual(report["rows_read"], 2)
            self.assertEqual(report["rows_written"], 2)
            self.assertEqual(report["duplicates_removed"], 0)
            self.assertEqual(len(rows), 2)

            self.assertTrue(
                any(
                    "Potential duplicate preserved" in flag["details"]
                    for flag in report["review_flags"]
                )
            )


if __name__ == "__main__":
    unittest.main()
