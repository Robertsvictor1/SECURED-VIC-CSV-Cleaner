"""SECUREDVIC CSV Cleaner v2: Streamlit interface for existing cleaner.py."""
import csv
import io
import json
import tempfile
from pathlib import Path

import streamlit as st
from cleaner import clean_csv

st.set_page_config(page_title="SECUREDVIC CSV Cleaner", page_icon="🧹", layout="wide")
st.title("🧹 SECUREDVIC CSV Cleaner")
st.caption("Clean CSV data, review issues, and download results. Local prototype.")
st.info("Use sample or authorized data only. This is a local development MVP, not a secure public customer portal.")

upload = st.file_uploader("Choose a CSV file", type=["csv"], max_upload_size=10)
if upload is None:
    st.write("Upload a CSV file to get started.")
    st.stop()

source_bytes = upload.getvalue()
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

st.subheader("Original data preview")
st.dataframe(preview, use_container_width=True, hide_index=True)
first, second = st.columns(2)
with first:
    required = st.multiselect("Required fields to flag when empty", normalized)
with second:
    dedupe = st.multiselect("Columns used for duplicate detection (empty = all)", normalized)
title_case = st.checkbox("Title-case recognized name columns (review names after cleaning)", value=False)
st.caption("Duplicate records are removed automatically using the selected key. Choose keys carefully; distinct records may share a name or email.")

input_signature = (source_bytes, tuple(required), tuple(dedupe), title_case)
if st.button("🧹 Clean CSV", type="primary"):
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
    st.caption("Only the first 100 review flags are displayed. The JSON download contains all flags.")
    st.download_button("⬇ Download cleaned CSV", cleaned,
                       file_name="securedvic_cleaned.csv", mime="text/csv")
    st.download_button("⬇ Download full JSON report", json.dumps(audit, indent=2),
                       file_name="securedvic_report.json", mime="application/json")
elif saved:
    st.warning("Options or input changed. Click Clean CSV again to generate updated results.")
