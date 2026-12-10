"""Additive, unverified evidence snapshots for station fields.

The caller owns transactions and connection lifetime. Nothing here changes claims,
count fields, or review decisions. Source references are identifiers only, not
approval to fetch a URL; query strings and fragments are deliberately discarded.
"""
from datetime import date
from urllib.parse import urlsplit, urlunsplit

from source_tools import _url

_COLUMNS = ('id', 'station_id', 'field', 'value', 'source_ref', 'snapshot',
            'quote', 'provider', 'observed_date')


def initialize(conn):
    """Create the additive evidence table, without committing caller work."""
    conn.execute('''CREATE TABLE IF NOT EXISTS station_field_evidence (
        id INTEGER PRIMARY KEY,
        station_id TEXT NOT NULL,
        field TEXT NOT NULL,
        value TEXT NOT NULL,
        source_ref TEXT NOT NULL,
        snapshot TEXT NOT NULL,
        quote TEXT NOT NULL,
        provider TEXT NOT NULL,
        observed_date TEXT NOT NULL
    )''')
    conn.execute('''CREATE INDEX IF NOT EXISTS station_field_evidence_lookup
                    ON station_field_evidence (station_id, field, id)''')


def _required(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(name + ' must be a nonempty string')


def sanitize_source_ref(source_ref):
    """Validate a public HTTPS reference and remove its query and fragment.

    This is syntactic validation only, not DNS validation or permission to fetch.
    URL credentials, non-public IP addresses and local hostnames are rejected.
    """
    normalized = _url(source_ref)
    parts = urlsplit(normalized)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, '', ''))


def save_evidence(conn, station_id, field, value, source_ref, snapshot, quote,
                  provider, observed_date):
    """Append evidence and return its record; never overwrite existing decisions.

    The station must exist, and the exact nonempty quote must occur in the supplied
    snapshot. This validates provenance consistency, not the truth of the claim or
    that the source concerns the station. Dates must be ISO calendar dates.
    """
    for name, item in (('station_id', station_id), ('field', field),
                       ('value', value), ('snapshot', snapshot), ('quote', quote),
                       ('provider', provider)):
        _required(item, name)
    if quote not in snapshot:
        raise ValueError('quote must occur in snapshot')
    if not isinstance(observed_date, str):
        raise ValueError('observed_date must be an ISO date')
    try:
        parsed = date.fromisoformat(observed_date)
        if parsed.isoformat() != observed_date:
            raise ValueError
    except ValueError:
        raise ValueError('observed_date must be an ISO date') from None
    source_ref = sanitize_source_ref(source_ref)
    if conn.execute('SELECT 1 FROM stations WHERE id = ?', (station_id,)).fetchone() is None:
        raise ValueError('unknown station_id')
    values = (station_id, field, value, source_ref, snapshot, quote, provider, observed_date)
    cursor = conn.execute('''INSERT INTO station_field_evidence
        (station_id, field, value, source_ref, snapshot, quote, provider, observed_date)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)''', values)
    return dict(zip(_COLUMNS, (cursor.lastrowid,) + values))


def list_evidence(conn, station_id, field=None):
    """List a station's evidence, optionally filtered by field, in insertion order."""
    _required(station_id, 'station_id')
    if field is not None:
        _required(field, 'field')
    sql = 'SELECT ' + ', '.join(_COLUMNS) + ' FROM station_field_evidence WHERE station_id = ?'
    params = (station_id,)
    if field is not None:
        sql += ' AND field = ?'
        params += (field,)
    cursor = conn.cursor()
    cursor.row_factory = None
    try:
        return [dict(zip(_COLUMNS, row)) for row in cursor.execute(sql + ' ORDER BY id', params)]
    finally:
        cursor.close()
