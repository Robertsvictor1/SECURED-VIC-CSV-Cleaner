#!/usr/bin/env python3
"""SECUREDVIC CSV Cleaner: conservative, offline CSV hygiene tool."""
import argparse
import csv
import json
import os
import re
import tempfile
from collections import Counter
from contextlib import ExitStack
from pathlib import Path

PHONE_HEADERS = {'phone', 'phone number', 'mobile', 'mobile phone', 'telephone', 'contact phone'}
ZIP_HEADERS = {'zip', 'zipcode', 'zip code', 'postal code', 'postcode'}
NAME_HEADERS = {'first name', 'last name', 'full name', 'customer name', 'client name', 'name'}
EMAIL_HEADERS = {'email', 'email address', 'e-mail', 'contact email'}
FORMULA_PREFIXES = ('=', '+', '-', '@', '\t', '\r')
EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
AUDIT_FIELDS = ['source_row', 'column', 'original_value', 'cleaned_value', 'reason']


def canon_header(s):
    return re.sub(r'[_\s]+', ' ', s.strip().lower())


def standardize_phone(value):
    if not value:
        return value, False
    digits = re.sub(r'\D', '', value)
    if len(digits) == 11 and digits.startswith('1'):
        digits = digits[1:]
    if len(digits) == 10:
        formatted = f'{digits[:3]}-{digits[3:6]}-{digits[6:10]}'
        return formatted, False
    return value, True


def standardize_zip(value):
    if not value:
        return value, False
    if re.fullmatch(r'\d{5}', value) or re.fullmatch(r'\d{5}-\d{4}', value):
        return value, False
    if re.fullmatch(r'\d{9}', value):
        return value[:5] + '-' + value[5:], False
    return value, True


def is_valid_email(value):
    if not value:
        return True
    return bool(EMAIL_RE.fullmatch(value))


def neutralize_formula(value):
    """Prevent spreadsheet formula injection by prefixing risky leading chars."""
    if value and value.startswith(FORMULA_PREFIXES):
        return "'" + value, True
    return value, False


def parse_cols(text):
    return [x.strip() for x in (text or '').split(',') if x.strip()]


def write_audit_csv(change_log, audit_path):
    audit_path.parent.mkdir(parents=True, exist_ok=True)
    with audit_path.open('x', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=AUDIT_FIELDS)
        writer.writeheader()
        for entry in change_log:
            writer.writerow({field: entry.get(field, '') for field in AUDIT_FIELDS})


def clean_csv(source, output, report_file, required=(), dedupe_on=(), title_case=False, audit_csv=None, approve_duplicate_removal=False):
    paths = [Path(source), Path(output), Path(report_file)]

    if audit_csv is not None:
        paths.append(Path(audit_csv))

    resolved_paths = [path.resolve() for path in paths]

    if len(set(resolved_paths)) != len(resolved_paths):
        raise ValueError(
            "Safety error: input, output, report, and audit paths must be different."
        )
    with source.open('r', encoding='utf-8-sig', newline='') as f:
        snippet = f.read(8192)
        f.seek(0)
        try:
            dialect = csv.Sniffer().sniff(snippet, delimiters=',;\t|')
        except csv.Error:
            dialect = csv.excel
        reader = csv.DictReader(f, dialect=dialect)
        headers = reader.fieldnames
        if not headers or all(not x or not x.strip() for x in headers):
            raise ValueError('CSV file has no header row.')
        if any(h is None or not h.strip() for h in headers):
            raise ValueError('All CSV columns must have a header.')
        normalized_headers = [h.strip() for h in headers]
        if len(set(normalized_headers)) != len(normalized_headers):
            raise ValueError('Duplicate column headers after trimming whitespace.')

        required = list(required)
        dedupe_on = list(dedupe_on)
        unknown = [h for h in required + dedupe_on if h not in normalized_headers]
        if unknown:
            raise ValueError('Unknown column(s): ' + ', '.join(unknown))

        outrows = []
        flags = []
        missing_counts = Counter()
        seen = set()
        duplicate_count = 0
        rows_read = 0
        transformations = Counter()
        change_log = []

        for line_num, original in enumerate(reader, 2):
            if None in original:
                raise ValueError(f'Row {line_num} contains more values than headers.')
            rows_read += 1
            row = {}
            issues = []

            for raw, header in zip(headers, normalized_headers):
                text = original[raw] or ''
                value = re.sub(r'\s+', ' ', text).strip()

                if value != text:
                    transformations['whitespace_cleaned_cells'] += 1
                    change_log.append({
                        'source_row': line_num,
                        'column': header,
                        'original_value': text,
                        'cleaned_value': value,
                        'reason': 'Whitespace standardized'
                    })

                normalized = canon_header(header)
                if normalized in PHONE_HEADERS:
                    revised, invalid = standardize_phone(value)
                    if invalid:
                        issues.append(f'Check phone: {header}')
                    elif revised != value:
                        transformations['phones_formatted'] += 1
                        change_log.append({
                            'source_row': line_num,
                            'column': header,
                            'original_value': value,
                            'cleaned_value': revised,
                            'reason': 'Phone number standardized'
                        })
                    value = revised
                elif normalized in ZIP_HEADERS:
                    revised, invalid = standardize_zip(value)
                    if invalid:
                        issues.append(f'Check US ZIP: {header}')
                    elif revised != value:
                        transformations['zips_formatted'] += 1
                        change_log.append({
                            'source_row': line_num,
                            'column': header,
                            'original_value': value,
                            'cleaned_value': revised,
                            'reason': 'US ZIP code standardized'
                        })
                    value = revised
                elif normalized in EMAIL_HEADERS:
                    if not is_valid_email(value):
                        issues.append(f'Check email: {header}')
                elif title_case and normalized in NAME_HEADERS and value:
                    revised = value.title()
                    if revised != value:
                        transformations['names_title_cased'] += 1
                        change_log.append({
                            'source_row': line_num,
                            'column': header,
                            'original_value': value,
                            'cleaned_value': revised,
                            'reason': 'Name title-cased (user enabled)'
                        })
                    value = revised

                safe_value, was_formula = neutralize_formula(value)
                if was_formula:
                    transformations['formulas_neutralized'] += 1
                    issues.append(f'Neutralized potential formula: {header}')
                    change_log.append({
                        'source_row': line_num,
                        'column': header,
                        'original_value': value,
                        'cleaned_value': safe_value,
                        'reason': 'Formula injection neutralized'
                    })
                    value = safe_value

                row[header] = value

            key_cols = dedupe_on or normalized_headers
            key = tuple(row[h].casefold() for h in key_cols)
            if key in seen:
                if approve_duplicate_removal:
                    duplicate_count += 1
                    flags.append({
                        'source_row': line_num,
                        'type': 'duplicate_removed',
                        'details': 'Duplicate based on: ' + ', '.join(key_cols)
                    })
                    continue
                else:
                    issues.append(
                        'Potential duplicate preserved: ' + ', '.join(key_cols)
                    )

            seen.add(key)

            for h in required:
                if not row[h]:
                    missing_counts[h] += 1
                    issues.append(f'Missing required: {h}')

            outrows.append(row)
            for issue in issues:
                flags.append({'source_row': line_num, 'type': 'review', 'details': issue})
    # Prevent accidental overwriting of existing files.
    destinations = [output, report_file]

    if audit_csv is not None:
        destinations.append(audit_csv)

    for destination in destinations:
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(
                f"Safety error: destination already exists: {destination}"
            )

        output.parent.mkdir(parents=True, exist_ok=True)
    report_file.parent.mkdir(parents=True, exist_ok=True)

    if audit_csv is not None:
        audit_csv.parent.mkdir(parents=True, exist_ok=True)

    report = {
        'input_file': str(source),
        'output_file': str(output),
        'audit_csv': str(audit_csv) if audit_csv else None,
        'rows_read': rows_read,
        'rows_written': len(outrows),
        'duplicates_removed': duplicate_count,
        'required_columns': required,
        'dedupe_columns': key_cols,
        'missing_required_counts': dict(missing_counts),
        'changes': dict(transformations),
        'change_log': change_log,
        'review_flags': flags,
        'note': (
            'No missing values were invented. '
            'Review flagged records manually. '
            'ZIP formatting assumes US ZIP codes. '
            'Potential spreadsheet formulas are prefixed '
            'with an apostrophe.'
        )
    }

    destinations = [output, report_file]

    if audit_csv is not None:
        destinations.append(audit_csv)

    with ExitStack() as stack:
        staged = {}

        # Prepare each file in a temporary directory on
        # the same filesystem as its final destination.
        for destination in destinations:
            temp_dir = Path(
                stack.enter_context(
                    tempfile.TemporaryDirectory(
                        dir=destination.parent
                    )
                )
            )

            staged[destination] = temp_dir / destination.name

        # Prepare cleaned CSV.
        with staged[output].open(
            'x',
            encoding='utf-8-sig',
            newline=''
        ) as f:
            writer = csv.DictWriter(
                f,
                fieldnames=normalized_headers
            )
            writer.writeheader()
            writer.writerows(outrows)

        # Prepare audit CSV.
        if audit_csv is not None:
            write_audit_csv(
                change_log,
                staged[audit_csv]
            )

        # Prepare JSON report.
        with staged[report_file].open(
            'x',
            encoding='utf-8'
        ) as f:
            json.dump(report, f, indent=2)

        # Publish only after all files are prepared.
        published = []

        try:
            for destination in destinations:
                os.link(
                    staged[destination],
                    destination
                )

                # Record file identity for safer rollback.
                info = destination.stat()

                published.append(
                    (
                        destination,
                        info.st_dev,
                        info.st_ino
                    )
                )

        except Exception:
            # Best-effort rollback of files created here.
            for path, device, inode in reversed(published):
                try:
                    current = path.stat()

                    if (
                        current.st_dev == device
                        and current.st_ino == inode
                    ):
                        path.unlink()

                except FileNotFoundError:
                    pass

            raise

    return report


def main():
    parser = argparse.ArgumentParser(description='Clean CSV files without changing sensitive identifiers.')
    parser.add_argument('input', type=Path, help='Source CSV file')
    parser.add_argument('-o', '--output', type=Path, help='Cleaned CSV output location')
    parser.add_argument('--report', type=Path, help='JSON report location')
    parser.add_argument('--audit-csv', type=Path, help='Optional CSV export of the before/after change log')
    parser.add_argument('--required', default='', help='Comma-separated required column names, exact capitalization')
    parser.add_argument('--dedupe-on', default='', help='Comma-separated columns used to identify duplicates (default: all)')
    parser.add_argument('--title-case-names', action='store_true', help='Opt-in capitalization for name columns; verify afterwards')
    args = parser.parse_args()

    if not args.input.is_file():
        parser.error('Input CSV file not found.')
    output = args.output or args.input.with_name(args.input.stem + '_cleaned.csv')
    report_path = args.report or args.input.with_name(args.input.stem + '_report.json')
    audit_path = args.audit_csv

    distinct_paths = {args.input.resolve(), output.resolve(), report_path.resolve()}
    if audit_path:
        distinct_paths.add(audit_path.resolve())
        expected_count = 4
    else:
        expected_count = 3
    if len(distinct_paths) != expected_count:
        parser.error('Input, output, report, and audit CSV must be different files.')

    try:
        report = clean_csv(
            args.input,
            output,
            report_path,
            parse_cols(args.required),
            parse_cols(args.dedupe_on),
            args.title_case_names,
            audit_path
        )
    except (ValueError, UnicodeError, OSError, csv.Error) as e:
        parser.error(str(e))

    print(f"Done. {report['rows_read']} read, {report['rows_written']} saved, "
          f"{report['duplicates_removed']} duplicates removed.")
    print(f"Clean CSV: {output}\nReview report: {report_path}")
    if audit_path:
        print(f"Audit CSV: {audit_path}")


if __name__ == '__main__':
    main()
