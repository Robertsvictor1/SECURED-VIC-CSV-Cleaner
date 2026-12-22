import csv
import io
from openpyxl import load_workbook


def get_excel_sheets(file_bytes):
    """Return the names of worksheets in an Excel file."""

    workbook = load_workbook(
        io.BytesIO(file_bytes),
        read_only=True,
        data_only=True
    )

    try:
        return workbook.sheetnames
    finally:
        workbook.close()


def excel_to_csv(file_bytes, sheet_name, header_row=1):
    """Convert a selected Excel worksheet into CSV data."""
    if not isinstance(header_row, int) or isinstance(header_row, bool):
        raise ValueError("Header row must be an integer.")

    if header_row < 1:
        raise ValueError("Header row must be 1 or greater.")
    workbook = load_workbook(
        io.BytesIO(file_bytes),
        read_only=True,
        data_only=True
    )

    try:
        if sheet_name not in workbook.sheetnames:
            raise ValueError("Selected worksheet does not exist.")

        sheet = workbook[sheet_name]

        output = io.StringIO()
        writer = csv.writer(output)

        for row in sheet.iter_rows(
    min_row=header_row,
    values_only=True
):
            values = [
                "" if value is None else str(value)
                for value in row
            ]

            writer.writerow(values)

        return output.getvalue()

    finally:
        workbook.close()