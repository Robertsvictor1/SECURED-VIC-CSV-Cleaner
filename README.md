# SECUREDVIC CSV Cleaner

A Python-based data-cleaning and automation tool developed by SECUREDVIC.

SECUREDVIC CSV Cleaner helps users organize, standardize, and clean CSV datasets by removing duplicate records, fixing formatting inconsistencies, identifying missing information, and generating detailed cleaning reports.

The project includes a Python command-line tool and a Streamlit-based web interface for easier interaction.

## Features

### Data Cleaning
- Remove duplicate records.
- Trim unnecessary spaces.
- Standardize US phone numbers.
- Format US ZIP codes.
- Identify missing required information.
- Flag invalid phone numbers and ZIP codes.
- Optionally standardize name capitalization.
- Preserve ZIP codes with leading zeros.

### Data Validation
- Detect duplicate entries using selected columns.
- Identify incomplete records.
- Flag records requiring manual review.
- Generate JSON reports summarizing cleaning operations.

### Web Interface
- Upload CSV files.
- Preview original datasets.
- Select columns for duplicate detection.
- Run cleaning operations with one click.
- View cleaning statistics.
- Preview cleaned data.
- Download cleaned CSV files.
- Download JSON cleaning reports.
