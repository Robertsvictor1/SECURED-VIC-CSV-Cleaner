import csv
import tempfile
import unittest
from pathlib import Path

from cleaner import clean_csv


class AuditCsvTests(unittest.TestCase):
    def test_audit_csv_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            src = tmp_path / 'input.csv'
            out = tmp_path / 'cleaned.csv'
            rep = tmp_path / 'report.json'
            audit = tmp_path / 'audit.csv'

            src.write_text(
                'Name,Phone,Zip\n'
                '  alice smith  ,(303) 555-1234,800141234\n',
                encoding='utf-8'
            )

            report = clean_csv(
                src,
                out,
                rep,
                title_case=True,
                audit_csv=audit
            )

            self.assertTrue(audit.is_file())
            self.assertEqual(report['audit_csv'], str(audit))

            with audit.open('r', encoding='utf-8-sig', newline='') as f:
                rows = list(csv.DictReader(f))

            self.assertGreaterEqual(len(rows), 3)
            self.assertEqual(
                list(rows[0].keys()),
                ['source_row', 'column', 'original_value', 'cleaned_value', 'reason']
            )
            reasons = {row['reason'] for row in rows}
            self.assertIn('Whitespace standardized', reasons)
            self.assertIn('Phone number standardized', reasons)
            self.assertIn('US ZIP code standardized', reasons)


if __name__ == '__main__':
    unittest.main()
