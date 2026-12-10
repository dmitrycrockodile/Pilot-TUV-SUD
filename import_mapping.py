"""Explicit, offline mapping of client CSV into the server import format.

Call preview_mapping(kind, csv_text, columns, constants={}).  Each target field
must occur exactly once in either columns (target -> source header) or constants
(target -> literal string). The result contains mapped rows and validation errors;
its csv value is available only if the entire input passes validation. No database
lookups or writes are performed, so the existing importer remains authoritative
for ID conflicts and transactional persistence.

For XLSX integration, explicitly pass spreadsheet.xlsx_to_csv(base64_xlsx) as
csv_text, then preview and confirm before sending the resulting csv and kind to
the existing import endpoint. Do not send client data to external services.
"""
import csv
import io
import math

SCHEMAS = {
    'stations': ('id', 'name', 'org', 'address', 'lat', 'lng'),
    'businesses': ('id', 'name', 'category', 'address', 'lat', 'lng'),
}


def preview_mapping(kind, csv_text, columns, constants=None):
    """Return {headers, rows, errors, csv}; errors have row, field and message.

    Configuration and malformed CSV errors raise ValueError. Row errors are
    collected without dropping rows; csv is None until all errors are resolved.
    Rows use server-normalized (trimmed) strings and row numbers start at 2.
    """
    if kind not in SCHEMAS or not isinstance(csv_text, str) or not csv_text.strip():
        raise ValueError('Provide a valid import type and CSV string.')
    if not isinstance(columns, dict) or (constants is not None and not isinstance(constants, dict)):
        raise ValueError('Columns and constants must be dictionaries.')
    constants = {} if constants is None else constants
    schema = SCHEMAS[kind]
    if set(columns) & set(constants) or set(columns) | set(constants) != set(schema):
        raise ValueError('Map every target field exactly once, using a column or constant.')
    if any(not isinstance(v, str) or not v for v in columns.values()):
        raise ValueError('Source column names must be nonempty strings.')
    if any(not isinstance(v, str) for v in constants.values()):
        raise ValueError('Constants must be strings.')

    try:
        reader = csv.DictReader(io.StringIO(csv_text, newline=''), strict=True)
        headers = reader.fieldnames
        if not headers or any(not h for h in headers) or len(headers) != len(set(headers)):
            raise ValueError('Source CSV must have unique, nonempty headers.')
        missing = set(columns.values()) - set(headers)
        if missing:
            raise ValueError('Unknown source columns: ' + ', '.join(sorted(missing)))
        rows, errors, seen = [], [], set()
        for source in reader:
            line = reader.line_num
            mapped = {field: (source.get(columns[field]) if field in columns else constants[field]) for field in schema}
            mapped = {field: value.strip() if isinstance(value, str) else '' for field, value in mapped.items()}
            rows.append(mapped)
            if None in source or any(value is None for value in source.values()):
                errors.append({'row': line, 'field': None, 'message': 'Row has a different number of cells than the header.'})
            for field, value in mapped.items():
                if not value:
                    errors.append({'row': line, 'field': field, 'message': 'Field is required.'})
                elif len(value) > 500:
                    errors.append({'row': line, 'field': field, 'message': 'Field exceeds 500 characters.'})
            identifier = mapped['id']
            if identifier:
                if identifier in seen:
                    errors.append({'row': line, 'field': 'id', 'message': 'Duplicate ID.'})
                seen.add(identifier)
            for field, limit in (('lat', 90), ('lng', 180)):
                if mapped[field]:
                    try:
                        value = float(mapped[field])
                        valid = math.isfinite(value) and -limit <= value <= limit
                    except ValueError:
                        valid = False
                    if not valid:
                        errors.append({'row': line, 'field': field, 'message': 'Invalid coordinate.'})
    except csv.Error as exc:
        raise ValueError('Invalid CSV: ' + str(exc)) from exc
    if not rows:
        errors.append({'row': None, 'field': None, 'message': 'CSV must contain at least one record.'})
    output = None
    if not errors:
        buffer = io.StringIO(newline='')
        writer = csv.DictWriter(buffer, fieldnames=schema, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
        output = buffer.getvalue()
    return {'headers': headers, 'rows': rows, 'errors': errors, 'csv': output}
