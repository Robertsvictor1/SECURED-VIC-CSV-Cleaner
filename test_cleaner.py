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
            report = clean_csv(src, d/'out.csv', d/'report.json', ['Email'], ['Name', 'Phone'])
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

if __name__ == '__main__':
    unittest.main()
