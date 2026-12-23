import csv
import json
import tempfile
import unittest
from pathlib import Path

from cleaner import clean_csv, is_valid_email, neutralize_formula


class SecurityTests(unittest.TestCase):
    def test_neutralize_formula(self):
        self.assertEqual(neutralize_formula('=SUM(A1:A2)'), ("'=SUM(A1:A2)", True))
        self.assertEqual(neutralize_formula('+1+1'), ("'+1+1", True))
        self.assertEqual(neutralize_formula('-100'), ("'-100", True))
        self.assertEqual(neutralize_formula('@cmd'), ("'@cmd", True))
        self.assertEqual(neutralize_formula('normal text'), ('normal text', False))
        self.assertEqual(neutralize_formula(''), ('', False))

    def test_is_valid_email(self):
        self.assertTrue(is_valid_email(''))
        self.assertTrue(is_valid_email('user@example.com'))
        self.assertTrue(is_valid_email('first.last+tag@sub.domain.org'))
        self.assertFalse(is_valid_email('not-an-email'))
        self.assertFalse(is_valid_email('missing-domain@'))
        self.assertFalse(is_valid_email('has space@example.com'))
        self.assertFalse(is_valid_email('no-dot@localhost'))

    def test_clean_csv_security_and_email_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            src = tmp_path / 'input.csv'
            out = tmp_path / 'cleaned.csv'
            rep = tmp_path / 'report.json'

            src.write_text(
                'Name,Email,Note\n'
                'Alice,alice@example.com,=HYPERLINK("http://evil")\n'
                'Bob,bad-email,Safe note\n',
                encoding='utf-8'
            )

            report = clean_csv(src, out, rep)

            with out.open('r', encoding='utf-8-sig', newline='') as f:
                rows = list(csv.DictReader(f))

            self.assertEqual(rows[0]['Note'], "'=HYPERLINK(\"http://evil\")")
            self.assertEqual(rows[1]['Email'], 'bad-email')

            self.assertEqual(report['changes'].get('formulas_neutralized'), 1)
            details = [flag['details'] for flag in report['review_flags']]
            self.assertIn('Neutralized potential formula: Note', details)
            self.assertIn('Check email: Email', details)

            loaded = json.loads(rep.read_text(encoding='utf-8'))
            self.assertTrue(
                any(entry['reason'] == 'Formula injection neutralized' for entry in loaded['change_log'])
            )


if __name__ == '__main__':
    unittest.main()
