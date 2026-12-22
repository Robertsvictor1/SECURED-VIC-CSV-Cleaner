#!/usr/bin/env python3
"""SECUREDVIC CSV Cleaner: conservative, offline CSV hygiene tool."""
import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path

PHONE_HEADERS = {'phone', 'phone number', 'mobile', 'mobile phone', 'telephone', 'contact phone'}
ZIP_HEADERS = {'zip', 'zipcode', 'zip code', 'postal code', 'postcode'}
NAME_HEADERS = {'first name', 'last name', 'full name', 'customer name', 'client name', 'name'}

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

def parse_cols(text):
    return [x.strip() for x in (text or '').split(',') if x.strip()]

def clean_csv(source, output, report_file, required=(), dedupe_on=(), title_case=False):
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
                row[header] = value
            key_cols = dedupe_on or normalized_headers
            key = tuple(row[h].casefold() for h in key_cols)
            if key in seen:
                duplicate_count += 1
                flags.append({'source_row': line_num, 'type': 'duplicate_removed',
                              'details': 'Duplicate based on: ' + ', '.join(key_cols)})
                continue
            seen.add(key)
            for h in required:
                if not row[h]:
                    missing_counts[h] += 1
                    issues.append(f'Missing required: {h}')
            outrows.append(row)
            for issue in issues:
                flags.append({'source_row': line_num, 'type': 'review', 'details': issue})
    output.parent.mkdir(parents=True, exist_ok=True)
    report_file.parent.mkdir(parents=True, exist_ok=True)
    with output.open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=normalized_headers)
        writer.writeheader()
        writer.writerows(outrows)
    report = {'input_file': str(source), 'output_file': str(output),
              'rows_read': rows_read, 'rows_written': len(outrows),
              'duplicates_removed': duplicate_count, 'required_columns': required,
              'dedupe_columns': key_cols, 'missing_required_counts': dict(missing_counts),
              'changes': dict(transformations),
              'change_log': change_log,
              'review_flags': flags,
              'note': 'No missing values were invented. Review flagged records manually. ZIP formatting assumes US ZIP codes.'}
    report_file.write_text(json.dumps(report, indent=2), encoding='utf-8')
    return report

def main():
    parser = argparse.ArgumentParser(description='Clean CSV files without changing sensitive identifiers.')
    parser.add_argument('input', type=Path, help='Source CSV file')
    parser.add_argument('-o', '--output', type=Path, help='Cleaned CSV output location')
    parser.add_argument('--report', type=Path, help='JSON report location')
    parser.add_argument('--required', default='', help='Comma-separated required column names, exact capitalization')
    parser.add_argument('--dedupe-on', default='', help='Comma-separated columns used to identify duplicates (default: all)')
    parser.add_argument('--title-case-names', action='store_true', help='Opt-in capitalization for name columns; verify afterwards')
    args = parser.parse_args()
    if not args.input.is_file():
        parser.error('Input CSV file not found.')
    output = args.output or args.input.with_name(args.input.stem + '_cleaned.csv')
    report_path = args.report or args.input.with_name(args.input.stem + '_report.json')
    if output.resolve() == args.input.resolve() or report_path.resolve() == args.input.resolve() or output.resolve() == report_path.resolve():
        parser.error('Input, output and report must be different files.')
    try:
        report = clean_csv(args.input, output, report_path, parse_cols(args.required), parse_cols(args.dedupe_on), args.title_case_names)
    except (ValueError, UnicodeError, OSError, csv.Error) as e:
        parser.error(str(e))
    print(f"Done. {report['rows_read']} read, {report['rows_written']} saved, "
          f"{report['duplicates_removed']} duplicates removed.")
    print(f"Clean CSV: {output}\nReview report: {report_path}")

if __name__ == '__main__':
    main()
