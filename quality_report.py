"""Offline quality metrics for an initialized pilot database.

``generate_report(conn)`` reads the caller's current transaction and returns a
JSON-serializable dictionary. It neither commits nor modifies the database.
Coverage counts stored data, not the accuracy or independent verification of it.
"""

from count_fields import FIELDS as COUNT_FIELDS

CLAIM_FIELDS = ('PTI', 'SGA', 'GGA')
STATUSES = ('needs review', 'approved', 'rejected')


def _present(value):
    return bool(value and value.strip())


def _field_metrics(fields, station_count):
    return {field: {'expected': station_count, 'recorded': 0, 'known': 0,
                    'with_source': 0, 'with_evidence': 0,
                    'by_status': {status: 0 for status in STATUSES}}
            for field in fields}


def _record(metric, known, source, evidence, status):
    metric['recorded'] += 1
    metric['known'] += int(known)
    metric['with_source'] += int(_present(source))
    metric['with_evidence'] += int(_present(evidence))
    _increment(metric['by_status'], status)


def _increment(mapping, value):
    # Preserve unfamiliar values rather than silently assigning a known category.
    key = value.strip() if isinstance(value, str) and value.strip() else '(missing)'
    mapping[key] = mapping.get(key, 0) + 1


def _table_exists(conn, name):
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type IN ('table', 'view') AND name = ?",
                        (name,)).fetchone() is not None


def generate_report(conn):
    """Return aggregate station, claim, provenance, link and route quality metrics.

    Expected coverage is one record per station per standard field. A known
    claim is not blank or 'Unknown' (case-insensitive); a known count is not
    NULL, so zero counts as known. Source/evidence coverage requires nonblank
    text. Status totals count records, not stations. Only records belonging to
    existing stations contribute to station-related metrics. Route mode 'google'
    is reported as live; unrecognized modes are separately counted as other.
    Station review defaults to 'needs review' when no review row exists, as in
    the application; missing optional review/evidence tables are reported as
    unavailable rather than treated as empty. Snapshot counts are independent of
    inline evidence and do not establish that a stored value is correct or matched.
    Source and provider breakdowns count records, not independent sources.
    The caller must provide the initialized core application schema.
    """
    stations = list(conn.execute('SELECT id, kind, source FROM stations'))
    station_ids = {row[0] for row in stations}
    kinds = {}
    for _, kind, _ in stations:
        kinds[kind] = kinds.get(kind, 0) + 1
    total = len(stations)
    station_kinds = {row[0]: row[1] for row in stations}
    reviews = None
    if _table_exists(conn, 'station_reviews'):
        review_rows = dict(conn.execute('SELECT station_id, status FROM station_reviews'))
        reviews = {'by_status': {}, 'by_kind': {}}
        for station_id, kind, _ in stations:
            status = review_rows.get(station_id, 'needs review')
            _increment(reviews['by_status'], status)
            _increment(reviews['by_kind'].setdefault(kind or '(missing)', {}), status)
    source_counts = {'stations': {}, 'claims': {}, 'count_fields': {}}
    for _, _, source in stations:
        _increment(source_counts['stations'], source)
    claims = _field_metrics(CLAIM_FIELDS, total)
    counts = _field_metrics(COUNT_FIELDS, total)
    by_kind = {kind: {'claims': _field_metrics(CLAIM_FIELDS, number),
                      'count_fields': _field_metrics(COUNT_FIELDS, number)}
               for kind, number in kinds.items()}
    for station_id, field, value, source, evidence, status in conn.execute(
            'SELECT station_id, field, value, source, evidence, status FROM claims'):
        if station_id not in station_ids or field not in claims:
            continue
        _increment(source_counts['claims'].setdefault(field, {}), source)
        known = _present(value) and value.strip().lower() != 'unknown'
        _record(claims[field], known, source, evidence, status)
        _record(by_kind[station_kinds[station_id]]['claims'][field], known, source, evidence, status)
    for station_id, field, value, source, evidence, status in conn.execute(
            'SELECT station_id, field, value, source, evidence, status FROM count_fields'):
        if station_id not in station_ids or field not in counts:
            continue
        _increment(source_counts['count_fields'].setdefault(field, {}), source)
        _record(counts[field], value is not None, source, evidence, status)
        _record(by_kind[station_kinds[station_id]]['count_fields'][field],
                value is not None, source, evidence, status)
    snapshots = None
    if _table_exists(conn, 'station_field_evidence'):
        snapshots = {'total': 0, 'stations': 0, 'by_field': {}, 'by_source': {},
                     'by_provider': {}, 'by_kind': {}}
        snapshot_stations = set()
        for station_id, field, source, provider in conn.execute(
                'SELECT station_id, field, source_ref, provider FROM station_field_evidence'):
            if station_id not in station_ids:
                continue
            snapshots['total'] += 1
            snapshot_stations.add(station_id)
            _increment(snapshots['by_field'], field)
            _increment(snapshots['by_source'], source)
            _increment(snapshots['by_provider'], provider)
            _increment(snapshots['by_kind'], station_kinds[station_id])
        snapshots['stations'] = len(snapshot_stations)
    provenance = {row[0] for row in conn.execute('SELECT station_id FROM discovery_provenance')}
    geocodes = {row[0] for row in conn.execute('SELECT station_id FROM geocode_provenance')}
    links = [(row[0], row[1]) for row in conn.execute(
        'SELECT station_id, company_id FROM station_company_links') if row[0] in station_ids]
    company_ids = {row[0] for row in conn.execute('SELECT id FROM companies')}
    company_employees = None
    if _table_exists(conn, 'company_employee_counts'):
        company_employees = _field_metrics(('employees',), len(company_ids))['employees']
        for company_id, value, source, evidence, status in conn.execute(
                'SELECT company_id, value, source, evidence, status FROM company_employee_counts'):
            if company_id in company_ids:
                _record(company_employees, value is not None, source, evidence, status)
    modes = {'mock': 0, 'live': 0, 'other': 0}
    for station_id, mode in conn.execute('SELECT station_id, mode FROM route_batches'):
        if station_id in station_ids:
            key = 'mock' if mode == 'mock' else 'live' if mode == 'google' else 'other'
            modes[key] += 1
    return {
        'stations': {'total': total, 'by_kind': kinds},
        'claims': claims,
        'count_fields': counts,
        'coverage_by_kind': by_kind,
        'company_employee_counts': company_employees,
        'station_reviews': reviews,
        'source_counts': source_counts,
        'evidence_snapshots': snapshots,
        'sources': {'stations_with_source': sum(_present(row[2]) for row in stations),
                    'stations_with_discovery_provenance': len(station_ids & provenance),
                    'stations_with_geocode_provenance': len(station_ids & geocodes)},
        'companies': {'total': conn.execute('SELECT COUNT(*) FROM companies').fetchone()[0],
                      'links': len(links),
                      'linked_stations': len({station for station, _ in links}),
                      'linked_companies': len({company for _, company in links})},
        'route_batches': {'total': sum(modes.values()), **modes},
    }
