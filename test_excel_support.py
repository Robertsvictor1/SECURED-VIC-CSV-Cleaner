import io
import unittest

from openpyxl import Workbook

from excel_support import get_excel_sheets, excel_to_csv


class ExcelSupportTests(unittest.TestCase):

    def create_workbook(self, empty=False):
        workbook = Workbook()

        if not empty:
            sheet = workbook.active
            sheet.append(["Name", "Phone"])
            sheet.append(["Alice", "3035550100"])

        buffer = io.BytesIO()
        workbook.save(buffer)
        workbook.close()

        return buffer.getvalue()

    def test_list_worksheets(self):
        workbook = Workbook()
        workbook.active.title = "Customers"
        workbook.create_sheet("Employees")

        buffer = io.BytesIO()
        workbook.save(buffer)
        workbook.close()

        sheets = get_excel_sheets(buffer.getvalue())

        self.assertEqual(
            sheets,
            ["Customers", "Employees"]
        )

    def test_excel_to_csv(self):
        data = self.create_workbook()

        result = excel_to_csv(
            data,
            "Sheet",
            header_row=1
        )

        self.assertIn("Name,Phone", result)
        self.assertIn("Alice,3035550100", result)

    def test_empty_worksheet(self):
        data = self.create_workbook(empty=True)

        result = excel_to_csv(
            data,
            "Sheet",
            header_row=1
        )

        self.assertEqual(result.strip(), "")

    def test_invalid_excel_file(self):
        invalid_data = b"This is not a valid Excel workbook."

        with self.assertRaises(Exception):
            get_excel_sheets(invalid_data)
    def test_invalid_header_rows(self):
        data = self.create_workbook()

        invalid_values = [
            0,
            -1,
            "abc",
            True
        ]

        for value in invalid_values:
            with self.subTest(header_row=value):
                with self.assertRaises(ValueError):
                    excel_to_csv(
                        data,
                        "Sheet",
                        header_row=value
                    )
if __name__ == "__main__":
    unittest.main()