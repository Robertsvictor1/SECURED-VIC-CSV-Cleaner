"""SECUREDVIC CSV Cleaner v2: Streamlit interface for existing cleaner.py."""
import csv
import io
import json
import tempfile
from pathlib import Path
from collections import defaultdict
import streamlit as st
from cleaner import (
    clean_csv,
    standardize_phone,
    standardize_zip,
    canon_header
)

import re
from excel_support import get_excel_sheets, excel_to_csv
def find_duplicate_rows(rows, columns, title_case=False):
    """Preview duplicates using the same normalization rules as cleaner.py."""

    seen = {}
    duplicates = []

    for index, row in enumerate(rows, start=2):
        normalized_row = {}

        for column, value in row.items():
            value = re.sub(r"\s+", " ", value or "").strip()
            header = canon_header(column)

            if header in {
                "phone", "phone number", "mobile",
                "mobile phone", "telephone", "contact phone"
            }:
                value, _ = standardize_phone(value)

            elif header in {
                "zip", "zipcode", "zip code",
                "postal code", "postcode"
            }:
                value, _ = standardize_zip(value)

            elif title_case and header in {
                "first name", "last name", "full name",
                "customer name", "client name", "name"
            }:
                value = value.title()

            normalized_row[column] = value

        key = tuple(
            normalized_row.get(column, "").casefold()
            for column in columns
        )

        if key in seen:
            duplicates.append({
                "Row": index,
                "Matches Row": seen[key],
                **row
            })
        else:
            seen[key] = index

    return duplicates

st.set_page_config(page_title="SECUREDVIC CSV Cleaner", page_icon="ðŸ§¹", layout="wide")
st.title("ðŸ§¹ SECUREDVIC CSV Cleaner")
st.caption("Clean CSV data, review issues, and download results. Local prototype.")
st.info("Use sample or authorized data only. This is a local development MVP, not a secure public customer portal.")

upload = st.file_uploader("Choose a CSV or Excel file",type=["csv", "xlsx"],max_upload_size=10)
if upload is None:
    st.write("Upload a CSV file to get started.")
    st.stop()

# Preserve the original uploaded file
original_file_bytes = upload.getvalue()
original_file_name = upload.name

# Create a separate copy for processing
source_bytes = original_file_bytes

# Handle Excel uploads
if upload.name.lower().endswith(".xlsx"):

    try:
        sheets = get_excel_sheets(source_bytes)

        selected_sheet = st.selectbox(
            "Select Excel Worksheet",
            sheets
        )

        # Let users select the header row
        header_row = st.number_input(
            "Select Header Row",
            min_value=1,
            max_value=1000,
            value=1,
            step=1,
            help="Choose the Excel row containing your column headings."
        )

        # Convert Excel worksheet to CSV
        csv_data = excel_to_csv(
            source_bytes,
            selected_sheet,
            header_row=int(header_row)
        )

        source_bytes = csv_data.encode("utf-8")

        st.info(
            f"Excel worksheet '{selected_sheet}' converted. "
            "Validating column headers..."
        )


    except Exception as error:
        st.error(f"Unable to read Excel file: {error}")
        st.stop()
try:
    text = source_bytes.decode("utf-8-sig")
    sample = text[:8192]
    try:
        style = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        style = csv.excel
    reader = csv.DictReader(io.StringIO(text), dialect=style)
    headers = reader.fieldnames or []
    if not headers or any(not h or not h.strip() for h in headers):
        raise ValueError("The file needs nonempty column headers.")
    normalized = [h.strip() for h in headers]
    if len(set(normalized)) != len(normalized):
        raise ValueError("Some column headers repeat after whitespace removal.")
    preview = []
    for index, row in enumerate(reader):
        if None in row:
            raise ValueError("Found a row with more fields than the column headers.")
        if index < 10:
            preview.append({h.strip(): row[h] for h in headers})
except (ValueError, UnicodeDecodeError, csv.Error) as error:
    st.error(f"Cannot read this CSV: {error}")
    st.stop()

# Allow users to download the unchanged original file
st.download_button(
    label="â¬‡ Download Original File",
    data=original_file_bytes,
    file_name=original_file_name,
    mime=(
        "text/csv"
        if original_file_name.lower().endswith(".csv")
        else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
)
st.subheader("Original data preview")
st.dataframe(preview, use_container_width=True, hide_index=True)
first, second = st.columns(2)
with first:
    required = st.multiselect("Required fields to flag when empty", normalized)
with second:
    dedupe = st.multiselect("Columns used for duplicate detection (empty = all)", normalized)
title_case = st.checkbox("Title-case recognized name columns (review names after cleaning)", value=False)

st.subheader("Duplicate Review")

# Read all records for duplicate detection
csv_text = source_bytes.decode("utf-8-sig")

reader = csv.DictReader(
    io.StringIO(csv_text),
    dialect=style
)

all_rows = list(reader)

# Use selected columns or all columns
duplicate_columns = dedupe if dedupe else normalized
if len(duplicate_columns) == 1:
    st.error(
        "HIGH-RISK DUPLICATE SETTING: "
        "You selected only one column for duplicate detection. "
        "Different records may share the same value. "
        "Review carefully before approving removal."
    )
potential_duplicates = find_duplicate_rows(
    all_rows,
    duplicate_columns,
    title_case=title_case
)

st.metric(
    "Potential Duplicate Records",
    len(potential_duplicates)
)

if potential_duplicates:

    st.warning(
        f"{len(potential_duplicates)} potential duplicate "
        "record(s) found. Review before removing."
    )

    st.dataframe(
        potential_duplicates[:100],
        use_container_width=True,
        hide_index=True
    )

    st.caption(
        "Showing up to 100 potential duplicates. "
        "The original uploaded file is unchanged."
    )

    confirm_removal = st.checkbox(
        "I have reviewed the potential duplicates "
        "and approve their removal."
    )
    if len(duplicate_columns) == 1:
        high_risk_confirm = st.checkbox(
            "I understand that using only one column "
            "may remove legitimate records."
        )

        confirm_removal = confirm_removal and high_risk_confirm
else:
    st.success("No potential duplicates detected.")
    confirm_removal = True
st.caption("Duplicate records are removed automatically using the selected key. Choose keys carefully; distinct records may share a name or email.")

input_signature = (source_bytes, tuple(required), tuple(dedupe), title_case)
if st.button(
    "ðŸ§¹ Clean CSV",
    type="primary",
    disabled=not confirm_removal
):
    try:
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            input_file = root / "uploaded.csv"
            output_file = root / "cleaned.csv"
            report_file = root / "report.json"
            input_file.write_bytes(source_bytes)
            report = clean_csv(input_file, output_file, report_file,
                               required=required, dedupe_on=dedupe, title_case=title_case)
            result_csv = output_file.read_bytes()
            report_copy = json.loads(report_file.read_text(encoding="utf-8"))
        st.session_state.csv_cleaner_result = (input_signature, result_csv, report_copy)
    except (ValueError, UnicodeError, OSError, csv.Error) as error:
        st.error(f"Cleaning failed: {error}")

saved = st.session_state.get("csv_cleaner_result")
if saved and saved[0] == input_signature:
    _, cleaned, audit = saved
    st.success("CSV cleaning complete. Review the report before using the data.")
    a, b, c = st.columns(3)
    a.metric("Rows read", audit["rows_read"])
    b.metric("Rows saved", audit["rows_written"])
    c.metric("Duplicates removed", audit["duplicates_removed"])
    st.subheader("Cleaned preview")
    cleaned_rows = list(csv.DictReader(io.StringIO(cleaned.decode("utf-8-sig"))))
    st.dataframe(cleaned_rows[:10], use_container_width=True, hide_index=True)
    st.subheader("Review report")
    st.json({"missing_required_counts": audit["missing_required_counts"],
             "changes": audit["changes"], "review_flags": audit["review_flags"][:100],
             "total_review_flags": len(audit["review_flags"])})
    st.subheader("Detailed Change Log")

    change_log = audit.get("change_log", [])

    st.metric("Total Recorded Changes", len(change_log))

    if change_log:
        st.dataframe(
            change_log[:100],
            use_container_width=True,
            hide_index=True
        )

        st.caption(
            "Showing up to 100 recorded changes. "
            "Download the JSON report for the complete audit history."
        )
    else:
        st.info("No data transformations were recorded.")
    st.caption("Only the first 100 review flags are displayed. The JSON download contains all flags.")
    st.download_button("â¬‡ Download cleaned CSV", cleaned,
                       file_name="securedvic_cleaned.csv", mime="text/csv")
    st.download_button("â¬‡ Download full JSON report", json.dumps(audit, indent=2),
                       file_name="securedvic_report.json", mime="application/json")
elif saved:
    st.warning("Options or input changed. Click Clean CSV again to generate updated results.")
