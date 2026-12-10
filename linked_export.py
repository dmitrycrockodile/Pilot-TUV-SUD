"""Offline, multi-table client dataset export.

``export_linked_dataset(connection)`` returns ZIP bytes containing UTF-8 CSVs.
All records are included, including unlinked records and rejected decisions; IDs
are the join keys. Empty tables still have headers. Optional tables missing from
older databases are represented by empty CSVs. No changes are committed and an
existing caller transaction is left open. Text cells beginning with spreadsheet
formula characters (including after whitespace) are prefixed with an apostrophe;
consumers needing exact original text must account for that escape.
"""
import csv
import io
import json
import zipfile

import historical_routes


# Fixed identifiers and columns: never interpolate caller-provided SQL.
_TABLES = {
    'stations': ('id', 'name', 'org', 'address', 'kind', 'source'),
    'companies': ('id', 'name', 'created_at'),
    'historical_pilot_records': ('station_id', 'batch_id', 'source_key', 'record_json', 'field_sources_json', 'public_source_json'),
    'station_whitespot': ('station_id', 'classification'),
    'company_employee_counts': ('company_id', 'value', 'evidence', 'source', 'status'),
    'station_company_links': ('station_id', 'company_id', 'evidence_source', 'evidence_note', 'reviewed_at'),
    'claims': ('station_id', 'field', 'proposed', 'value', 'evidence', 'source', 'checked', 'status'),
    'station_field_evidence': ('id', 'station_id', 'field', 'value', 'source_ref', 'snapshot', 'quote', 'provider', 'observed_date'),
    'count_fields': ('station_id', 'field', 'value', 'evidence', 'source', 'status'),
    'discovery_provenance': ('station_id', 'provider_id', 'query_organization', 'website', 'saved_at', 'verification'),
    'station_reviews': ('station_id', 'status'),
    'station_edit_history': ('id', 'station_id', 'changed_at', 'changes_json'),
    'station_coordinates': ('station_id', 'lat', 'lng'),
    'geocode_provenance': ('station_id', 'provider', 'address', 'saved_at'),
    'station_company_link_history': ('id', 'station_id', 'company_id', 'action', 'evidence_source', 'evidence_note', 'reviewed_at', 'changed_at'),
    'nearby_businesses': ('id', 'name', 'category', 'address', 'lat', 'lng'),
    'company_match_decisions': ('station_id', 'business_id', 'decision', 'updated_at'),
    'mock_routes': ('station_id', 'name', 'category', 'minutes', 'distance'),
    'route_batches': ('id', 'station_id', 'mode', 'created_at'),
    'route_batch_results': ('batch_id', 'position', 'business_id', 'result_json'),
}
_REQUIRED = {'stations', 'companies', 'station_company_links', 'claims'}


def _safe(value):
    if value is None:
        return ''
    if isinstance(value, str) and (value.startswith(('\t', '\r', '\n')) or value.lstrip().startswith(('=', '+', '-', '@'))):
        return "'" + value
    return value


def _route_details(raw):
    try:
        item = json.loads(raw)
        if not isinstance(item, dict):
            raise ValueError('not an object')
        route = item.get('route')
        if item.get('error'):
            return ('error', '', '', '', '', '', '', item['error'])
        if not isinstance(route, dict):
            raise ValueError('missing route')
        return ('success', route.get('provider', ''), route.get('distance_meters', ''),
                route.get('seconds', ''), route.get('direction', ''),
                route.get('routing_preference', ''), route.get('calculated_at', ''), '')
    except (ValueError, TypeError):
        return ('invalid_result', '', '', '', '', '', '', 'Invalid stored route result')


def export_linked_dataset(connection):
    """Return an in-memory ZIP of linked CSV tables from an SQLite connection.

    Route batches retain their actual mode; results expose provider, success/error
    and raw JSON. mock_routes are explicitly marked as fictional examples. A
    savepoint gives all reads one SQLite snapshot without committing caller work.
    Missing required tables raise ValueError; incompatible schemas raise SQLite errors.
    """
    output = io.BytesIO()
    cursor = connection.cursor()
    cursor.row_factory = None
    cursor.execute('SAVEPOINT linked_export_snapshot')
    try:
        existing = {row[0] for row in cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        missing = _REQUIRED - existing
        if missing:
            raise ValueError('Missing required export tables: ' + ', '.join(sorted(missing)))
        with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
            for table, columns in _TABLES.items():
                extra = ()
                if table == 'mock_routes':
                    extra = ('data_status',)
                elif table == 'route_batch_results':
                    extra = ('result_status', 'provider', 'distance_meters', 'seconds', 'direction', 'routing_preference', 'calculated_at', 'error')
                text = io.StringIO(newline='')
                writer = csv.writer(text, lineterminator='\r\n')
                writer.writerow(columns + extra)
                if table in existing:
                    names = ', '.join('"' + col + '"' for col in columns)
                    # Ordering by all columns makes exports stable even without a primary key.
                    rows = cursor.execute('SELECT ' + names + ' FROM "' + table + '" ORDER BY ' + names)
                    for row in rows:
                        if table == 'mock_routes':
                            row += ('fictional mock example',)
                        elif table == 'route_batch_results':
                            row += _route_details(row[3])
                        writer.writerow([_safe(value) for value in row])
                archive.writestr(table + '.csv', text.getvalue().encode('utf-8'))
            # These are a separate historical model dataset, not live route batches
            # or verified customer relationships; retain every original model result.
            historical = {
                'provenance': 'Historical representative OSRM/FOSSGIS driving model results from 2026-11-21, based on OpenStreetMap; no live traffic. Target-to-station direction. Not a complete search, current availability, verified entrances, or evidence of customer relationships. Station status describes station evidence, not route success. © OpenStreetMap contributors, ODbL.',
                'results': historical_routes.load_historical_routes(),
            }
            archive.writestr('historical_routes.json', json.dumps(historical, ensure_ascii=False, indent=2).encode('utf-8'))
        cursor.execute('RELEASE SAVEPOINT linked_export_snapshot')
    except BaseException:
        cursor.execute('ROLLBACK TO SAVEPOINT linked_export_snapshot')
        cursor.execute('RELEASE SAVEPOINT linked_export_snapshot')
        raise
    finally:
        cursor.close()
    return output.getvalue()
