"""Standalone, additive text-and-source research cases.

All functions use a caller-owned SQLite connection and transaction; initialize does
not commit. Sources are supplied text, never fetched. Findings are proposals, not
station claims. A quote establishes traceability, not truth or applicability.

Retention warning: append-only guards provide no built-in deletion workflow. Do not
use this store for data requiring erasure until an administrative retention process
is implemented. URL query filtering is heuristic and cannot identify every secret;
callers must supply non-sensitive URLs and snapshots.
"""
from datetime import date
from urllib.parse import parse_qsl, urlsplit

from source_tools import _url

FIELDS = ('address', 'network', 'operator', 'PTI', 'SGA', 'GGA')
SERVICE_FIELDS = ('PTI', 'SGA', 'GGA')
DECISIONS = ('approved', 'rejected')


def initialize(conn):
    """Create independent tables and append-only guards without committing."""
    statements = [
        '''CREATE TABLE IF NOT EXISTS research_cases (
            id INTEGER PRIMARY KEY, station_id TEXT NOT NULL UNIQUE, subject TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)''',
        '''CREATE TABLE IF NOT EXISTS research_sources (
            id INTEGER PRIMARY KEY, case_id INTEGER NOT NULL REFERENCES research_cases(id),
            source_ref TEXT NOT NULL, snapshot TEXT NOT NULL, provider TEXT NOT NULL,
            source_type TEXT NOT NULL, rights_confirmed INTEGER NOT NULL CHECK(rights_confirmed = 1),
            observed_date TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)''',
        '''CREATE TABLE IF NOT EXISTS research_findings (
            id INTEGER PRIMARY KEY, case_id INTEGER NOT NULL REFERENCES research_cases(id),
            source_id INTEGER NOT NULL REFERENCES research_sources(id), field TEXT NOT NULL,
            value TEXT NOT NULL, quote TEXT NOT NULL, scope TEXT NOT NULL,
            ai_provider TEXT NOT NULL, ai_model TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)''',
        '''CREATE TABLE IF NOT EXISTS research_decisions (
            id INTEGER PRIMARY KEY, finding_id INTEGER NOT NULL REFERENCES research_findings(id),
            decision TEXT NOT NULL CHECK (decision IN ('approved', 'rejected')),
            reviewer TEXT NOT NULL, note TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)''',
        'CREATE INDEX IF NOT EXISTS research_sources_case ON research_sources(case_id, id)',
        'CREATE INDEX IF NOT EXISTS research_findings_case ON research_findings(case_id, id)',
        'CREATE INDEX IF NOT EXISTS research_decisions_finding ON research_decisions(finding_id, id)',
    ]
    for statement in statements:
        conn.execute(statement)
    # Evidence and decisions must remain stable even if foreign_keys is disabled.
    for table in ('research_cases', 'research_sources', 'research_findings', 'research_decisions'):
        for action in ('UPDATE', 'DELETE'):
            conn.execute('''CREATE TRIGGER IF NOT EXISTS %s_no_%s BEFORE %s ON %s
                BEGIN SELECT RAISE(ABORT, 'research records are append-only'); END''' %
                (table, action.lower(), action, table))


def _text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(name + ' must be a nonempty string')
    return value


def _id(value, name):
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise ValueError(name + ' must be a positive integer')
    return value


def _rows(conn, sql, args=()):
    cursor = conn.cursor()
    cursor.row_factory = None
    try:
        cursor.execute(sql, args)
        names = [column[0] for column in cursor.description]
        return [dict(zip(names, row)) for row in cursor.fetchall()]
    finally:
        cursor.close()


def _exists(conn, table, identifier):
    if conn.execute('SELECT 1 FROM ' + table + ' WHERE id = ?', (identifier,)).fetchone() is None:
        raise ValueError('unknown ' + table)


def get_or_create_case(conn, station_id, subject):
    """Return the unique case for a station, creating it atomically if absent.

    Station IDs are opaque references; callers validate station existence. A later
    subject does not replace the original. The caller owns commit and rollback.
    """
    _text(station_id, 'station_id')
    _text(subject, 'subject')
    conn.execute('INSERT INTO research_cases (station_id, subject) VALUES (?, ?) '
                 'ON CONFLICT(station_id) DO NOTHING', (station_id, subject))
    case_id = conn.execute('SELECT id FROM research_cases WHERE station_id = ?', (station_id,)).fetchone()[0]
    return get_case(conn, case_id)


def create_case(conn, station_id, subject):
    """Create or retrieve the unique case for a station."""
    return get_or_create_case(conn, station_id, subject)


def get_case(conn, case_id):
    """Return case, source snapshots, findings, decision history and unknown defaults.

    fields contains lists of proposals, not a selected or automatically accepted
    value. An empty list means Unknown. Decisions remain attached to each finding.
    """
    _id(case_id, 'case_id')
    cases = _rows(conn, 'SELECT * FROM research_cases WHERE id = ?', (case_id,))
    if not cases:
        raise ValueError('unknown case_id')
    result = cases[0]
    result['sources'] = _rows(conn, 'SELECT * FROM research_sources WHERE case_id = ? ORDER BY id', (case_id,))
    findings = _rows(conn, 'SELECT * FROM research_findings WHERE case_id = ? ORDER BY id', (case_id,))
    decisions = _rows(conn, '''SELECT d.* FROM research_decisions d JOIN research_findings f
                              ON f.id = d.finding_id WHERE f.case_id = ? ORDER BY d.id''', (case_id,))
    by_finding = {finding['id']: finding for finding in findings}
    for finding in findings:
        finding['decisions'] = []
    for decision in decisions:
        by_finding[decision['finding_id']]['decisions'].append(decision)
    result['findings'] = findings
    result['fields'] = {field: [f for f in findings if f['field'] == field] for field in FIELDS}
    return result


def add_source(conn, case_id, source_ref, snapshot, provider, observed_date, source_type, rights_confirmed):
    """Save supplied text and normalized HTTPS reference, including its query; never fetch.

    rights_confirmed is an explicit caller assertion, not independently verified.
    URLs may contain sensitive query parameters and must be handled accordingly.
    """
    _id(case_id, 'case_id')
    for name, value in (('snapshot', snapshot), ('provider', provider)):
        _text(value, name)
    if not isinstance(observed_date, str):
        raise ValueError('observed_date must be an ISO date')
    try:
        if date.fromisoformat(observed_date).isoformat() != observed_date:
            raise ValueError
    except ValueError:
        raise ValueError('observed_date must be an ISO date') from None
    _text(source_type, 'source_type')
    if rights_confirmed is not True:
        raise ValueError('rights_confirmed must be true')
    source_ref = _url(source_ref)
    sensitive = ('token', 'secret', 'password', 'passwd', 'credential', 'auth', 'signature', 'api_key', 'apikey', 'access_key', 'session', 'code')
    for key, _ in parse_qsl(urlsplit(source_ref).query, keep_blank_values=True):
        normalized = key.lower().replace('-', '_')
        if any(term in normalized for term in sensitive):
            raise ValueError('source URL contains a potentially sensitive query parameter')
    _exists(conn, 'research_cases', case_id)
    identifier = conn.execute('''INSERT INTO research_sources
        (case_id, source_ref, snapshot, provider, observed_date, source_type, rights_confirmed)
        VALUES (?, ?, ?, ?, ?, ?, ?)''',
        (case_id, source_ref, snapshot, provider, observed_date, source_type, 1)).lastrowid
    return _rows(conn, 'SELECT * FROM research_sources WHERE id = ?', (identifier,))[0]


def propose_finding(conn, case_id, source_id, field, value, quote, scope, ai_provider, ai_model):
    """Append a proposal with scope and generation provenance; Unknown may omit quote."""
    _id(case_id, 'case_id')
    _id(source_id, 'source_id')
    if field not in FIELDS:
        raise ValueError('unsupported field')
    _text(value, 'value')
    for name, item in (('scope', scope), ('ai_provider', ai_provider), ('ai_model', ai_model)):
        _text(item, name)
    if not isinstance(quote, str) or (value != 'Unknown' and not quote.strip()):
        raise ValueError('quote is required unless value is Unknown')
    if field in SERVICE_FIELDS and value not in ('Yes', 'No', 'Unknown'):
        raise ValueError('service value must be Yes, No, or Unknown')
    sources = _rows(conn, 'SELECT snapshot FROM research_sources WHERE id = ? AND case_id = ?',
                    (source_id, case_id))
    if not sources:
        raise ValueError('source does not belong to case')
    if quote not in sources[0]['snapshot']:
        raise ValueError('quote must occur in snapshot')
    identifier = conn.execute('''INSERT INTO research_findings
        (case_id, source_id, field, value, quote, scope, ai_provider, ai_model)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
        (case_id, source_id, field, value, quote, scope, ai_provider, ai_model)).lastrowid
    return _rows(conn, 'SELECT * FROM research_findings WHERE id = ?', (identifier,))[0]


def review_finding(conn, case_id, finding_id, decision, reviewer, note=''):
    """Append a human decision; subsequent decisions never replace history."""
    _id(case_id, 'case_id')
    _id(finding_id, 'finding_id')
    if decision not in DECISIONS:
        raise ValueError('decision must be approved or rejected')
    _text(reviewer, 'reviewer')
    if not isinstance(note, str):
        raise ValueError('note must be a string')
    if conn.execute('SELECT 1 FROM research_findings WHERE id = ? AND case_id = ?',
                    (finding_id, case_id)).fetchone() is None:
        raise ValueError('finding does not belong to case')
    identifier = conn.execute('''INSERT INTO research_decisions (finding_id, decision, reviewer, note)
                                 VALUES (?, ?, ?, ?)''', (finding_id, decision, reviewer, note)).lastrowid
    return _rows(conn, 'SELECT * FROM research_decisions WHERE id = ?', (identifier,))[0]
