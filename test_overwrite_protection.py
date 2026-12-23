import tempfile
import unittest
from pathlib import Path

from cleaner import clean_csv


class OverwriteProtectionTests(unittest.TestCase):

    def test_input_output_conflict(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)

            source = folder / "original.csv"
            report = folder / "report.json"

            original = "Name,Email\nVictor,victor@example.com\n"
            source.write_text(original, encoding="utf-8")

            with self.assertRaises(ValueError):
                clean_csv(
                    source=source,
                    output=source,
                    report_file=report
                )

            self.assertEqual(
                source.read_text(encoding="utf-8"),
                original
            )

            self.assertFalse(report.exists())

    def test_output_report_conflict(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)

            source = folder / "original.csv"
            output = folder / "cleaned.csv"

            source.write_text(
                "Name,Email\nVictor,victor@example.com\n",
                encoding="utf-8"
            )

            with self.assertRaises(ValueError):
                clean_csv(
                    source=source,
                    output=output,
                    report_file=output
                )

            self.assertFalse(output.exists())

    def test_audit_output_conflict(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)

            source = folder / "original.csv"
            output = folder / "cleaned.csv"
            report = folder / "report.json"

            source.write_text(
                "Name,Email\nVictor,victor@example.com\n",
                encoding="utf-8"
            )

            with self.assertRaises(ValueError):
                clean_csv(
                    source=source,
                    output=output,
                    report_file=report,
                    audit_csv=output
                )

            self.assertFalse(output.exists())
            self.assertFalse(report.exists())

    def test_input_report_conflict(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)

            source = folder / "original.csv"
            output = folder / "cleaned.csv"

            original = "Name,Email\nVictor,victor@example.com\n"
            source.write_text(original, encoding="utf-8")

            with self.assertRaises(ValueError):
                clean_csv(
                    source=source,
                    output=output,
                    report_file=source
                )

            self.assertEqual(
                source.read_text(encoding="utf-8"),
                original
            )

            self.assertFalse(output.exists())
    def test_existing_output_not_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)

            source = folder / "original.csv"
            output = folder / "cleaned.csv"
            report = folder / "report.json"

            original = "Name,Email\nVictor,victor@example.com\n"
            existing = "IMPORTANT EXISTING DATA"

            source.write_text(original, encoding="utf-8")
            output.write_text(existing, encoding="utf-8")

            with self.assertRaises(FileExistsError):
                clean_csv(
                    source=source,
                    output=output,
                    report_file=report
                )

            self.assertEqual(
                output.read_text(encoding="utf-8"),
                existing
            )

            self.assertEqual(
                source.read_text(encoding="utf-8"),
                original
            )

            self.assertFalse(report.exists())
    def test_existing_report_not_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)

            source = folder / "original.csv"
            output = folder / "cleaned.csv"
            report = folder / "report.json"

            original = "Name,Email\nVictor,victor@example.com\n"
            existing_report = '{"important": "preserve this"}'

            source.write_text(original, encoding="utf-8")
            report.write_text(existing_report, encoding="utf-8")

            with self.assertRaises(FileExistsError):
                clean_csv(
                    source=source,
                    output=output,
                    report_file=report
                )

            self.assertEqual(
                report.read_text(encoding="utf-8"),
                existing_report
            )

            self.assertEqual(
                source.read_text(encoding="utf-8"),
                original
            )

            self.assertFalse(output.exists())
    def test_existing_audit_not_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)

            source = folder / "original.csv"
            output = folder / "cleaned.csv"
            report = folder / "report.json"
            audit = folder / "audit.csv"

            original = "Name,Email\nVictor,victor@example.com\n"
            existing_audit = "IMPORTANT AUDIT HISTORY"

            source.write_text(original, encoding="utf-8")
            audit.write_text(existing_audit, encoding="utf-8")

            with self.assertRaises(FileExistsError):
                clean_csv(
                    source=source,
                    output=output,
                    report_file=report,
                    audit_csv=audit
                )

            self.assertEqual(
                audit.read_text(encoding="utf-8"),
                existing_audit
            )

            self.assertEqual(
                source.read_text(encoding="utf-8"),
                original
            )

            self.assertFalse(output.exists())
            self.assertFalse(report.exists())
    def test_cleanup_after_report_failure(self):
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)

            source = folder / "original.csv"
            output = folder / "cleaned.csv"
            report = folder / "report.json"

            original = "Name,Email\nVictor,victor@example.com\n"

            source.write_text(original, encoding="utf-8")

            with patch(
                "cleaner.json.dump",
                side_effect=OSError("Simulated report failure")
            ):
                with self.assertRaises(OSError):
                    clean_csv(
                        source=source,
                        output=output,
                        report_file=report
                    )

            self.assertEqual(
                source.read_text(encoding="utf-8"),
                original
            )

            self.assertFalse(output.exists())
            self.assertFalse(report.exists())
    def test_rollback_when_second_publish_fails(self):
        from unittest.mock import patch
        import os

        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)

            source = folder / "original.csv"
            output = folder / "cleaned.csv"
            report = folder / "report.json"

            original = "Name,Email\nVictor,victor@example.com\n"
            source.write_text(original, encoding="utf-8")

            real_link = os.link
            calls = 0

            def fail_second_link(src, dst, *args, **kwargs):
                nonlocal calls
                calls += 1

                if calls == 2:
                    raise OSError("Simulated publish failure")

                return real_link(src, dst, *args, **kwargs)

            with patch("cleaner.os.link", side_effect=fail_second_link):
                with self.assertRaises(OSError):
                    clean_csv(
                        source=source,
                        output=output,
                        report_file=report
                    )

            self.assertEqual(
                source.read_text(encoding="utf-8"),
                original
            )

            self.assertFalse(output.exists())
            self.assertFalse(report.exists())
    def test_rollback_when_third_publish_fails(self):
        from unittest.mock import patch
        import os

        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)

            source = folder / "original.csv"
            output = folder / "cleaned.csv"
            report = folder / "report.json"
            audit = folder / "audit.csv"

            original = "Name,Email\nVictor,victor@example.com\n"
            source.write_text(original, encoding="utf-8")

            real_link = os.link
            calls = 0

            def fail_third_link(src, dst, *args, **kwargs):
                nonlocal calls
                calls += 1

                if calls == 3:
                    raise OSError("Simulated third-file publish failure")

                return real_link(src, dst, *args, **kwargs)

            with patch("cleaner.os.link", side_effect=fail_third_link):
                with self.assertRaises(OSError):
                    clean_csv(
                        source=source,
                        output=output,
                        report_file=report,
                        audit_csv=audit
                    )

            self.assertEqual(
                source.read_text(encoding="utf-8"),
                original
            )

            self.assertFalse(output.exists())
            self.assertFalse(report.exists())
            self.assertFalse(audit.exists())
if __name__ == "__main__":
    unittest.main()