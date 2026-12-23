import csv
import json
import tempfile
import unittest
from pathlib import Path
from cleaner import clean_csv, standardize_phone, standardize_zip

class CleanerTests(unittest.TestCase):
    def test_formatters(self):
        self.assertEqual(standardize_phone('(303) 555-0100'), ('303-555-0100', False))
        self.assertEqual(standardize_phone('bad phone'), ('bad phone', True))
        self.assertEqual(standardize_zip('802031234'), ('80203-1234', False))
        self.assertEqual(standardize_zip('00501'), ('00501', False))

    def test_cleanup_and_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            src = d/'input.csv'
            src.write_text('Name,Phone,ZIP,Email\n Alice ,(303) 555-0100,00501,\nAlice,3035550100,00501,\nBob,bad,802031234,b@example.com\n'.replace('\n','\n'))
            report = clean_csv(
                src,
                d/'out.csv',
                d/'report.json',
                ['Email'],
                ['Name', 'Phone'],
                approve_duplicate_removal=True
            )
            self.assertEqual(report['rows_read'], 3)
            self.assertEqual(report['rows_written'], 2)
            self.assertEqual(report['duplicates_removed'], 1)
            self.assertEqual(report['missing_required_counts']['Email'], 1)
            with (d/'out.csv').open(encoding='utf-8-sig', newline='') as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(rows[0]['ZIP'], '00501')
            self.assertEqual(rows[0]['Phone'], '303-555-0100')
            self.assertEqual(rows[1]['ZIP'], '80203-1234')
            self.assertTrue((d/'report.json').exists())
    def test_detailed_audit_tracking(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)

            src = d / "audit_input.csv"
            output = d / "audit_cleaned.csv"
            report_file = d / "audit_report.json"

            src.write_text(
                "Client Name,Phone,ZIP\n"
                " alice jones ,3035550100,802031234\n",
                encoding="utf-8"
            )

            report = clean_csv(
                src,
                output,
                report_file,
                title_case=True
            )

            changes = report["change_log"]

            self.assertEqual(len(changes), 4)

            expected_reasons = {
                "Whitespace standardized",
                "Phone number standardized",
                "US ZIP code standardized",
                "Name title-cased (user enabled)"
            }

            actual_reasons = {
                change["reason"] for change in changes
            }

            self.assertEqual(actual_reasons, expected_reasons)

            for change in changes:
                self.assertEqual(change["source_row"], 2)
                self.assertIn("column", change)
                self.assertIn("original_value", change)
                self.assertIn("cleaned_value", change)
                self.assertNotEqual(
                    change["original_value"],
                    change["cleaned_value"]
                )

            saved_report = json.loads(
                report_file.read_text(encoding="utf-8")
            )

            self.assertEqual(saved_report["change_log"], changes)
    def test_duplicate_removal_by_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)

            source = d / "duplicates.csv"
            output = d / "cleaned.csv"
            report_file = d / "report.json"

            source.write_text(
                "Name,Email,Phone\n"
                "Alice,alice@example.com,3035550100\n"
                "Alice,alice@example.com,3035550100\n"
                "Alice,alice2@example.com,3035550101\n"
                "Bob,bob@example.com,3035550102\n",
                encoding="utf-8"
            )

            report = clean_csv(
                source,
                output,
                report_file,
                dedupe_on=["Name"],
                approve_duplicate_removal=True
            )

            self.assertEqual(report["rows_read"], 4)
            self.assertEqual(report["rows_written"], 2)
            self.assertEqual(report["duplicates_removed"], 2)

            duplicate_rows = [
                flag["source_row"]
                for flag in report["review_flags"]
                if flag["type"] == "duplicate_removed"
            ]

            self.assertEqual(duplicate_rows, [3, 4])

            with output.open(
                encoding="utf-8-sig",
                newline=""
            ) as file:
                rows = list(csv.DictReader(file))

            self.assertEqual(
                [row["Name"] for row in rows],
                ["Alice", "Bob"]
            )
if __name__ == '__main__':
    unittest.main()
