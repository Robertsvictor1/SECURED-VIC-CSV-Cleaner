# SECUREDVIC CSV Cleaner MVP

A **free-to-run, offline Python command-line tool** for cleaning customer or business CSV data. Uses only the Python standard library (Python 3.9+). You can commit this folder to GitHub to demonstrate your automation skills.

## What it does
- Trims extra spaces in all cells and cleans header whitespace.
- Removes duplicate rows (matching case-insensitively) using all columns, or your selected columns.
- Formats recognizable US 10-digit phone numbers and ZIP+4 values.
- Flags malformed phone/ZIP fields and missing required values without inventing data.
- Optionally title-cases a few recognized name fields (off by default).
- Generates a cleaned CSV and a JSON audit report (including source-row review flags).
- Keeps ZIP codes as text so leading zeros remain intact.

## Run
Install Python 3.9 or newer, open a terminal in this folder, then run:

```bash
python cleaner.py sample_customers.csv --required "Client Name,Email" --dedupe-on "Client Name,Phone"
```

Output: `sample_customers_cleaned.csv` and `sample_customers_report.json`.

For your own file:
```bash
python cleaner.py input.csv -o cleaned.csv --report audit.json --required "Name,Email" --dedupe-on "Email"
```

`--required` and `--dedupe-on` column names must match the CSV headers (after trimming spaces). Omit `--dedupe-on` to compare entire rows. Use `--title-case-names` only for datasets where changing name formatting is acceptable.

## Run tests
```bash
python -m unittest test_cleaner.py -v
```

## Important limitations
- No automatic address parsing, geocoding, missing ZIP lookup, or email validation.
- Phone and ZIP formatting assumes US data. Review international entries manually.
- Deduplicating with non-unique keys (for example, name only) might remove valid records. Keep your original CSV.
- Report contains original row numbers. It can contain personal information in paths, but does not repeat full person records.
- This is a local MVP, not a hosted service, production-ready compliance system, or guaranteed income source.

## Monetization idea
Offer a **human-reviewed CSV cleanup service** using this script, not a promise that the script will fix every record. Start with small, authorized, non-sensitive sample datasets. Quote a fixed price only after inspecting complexity. Do not publish customer data on GitHub.
