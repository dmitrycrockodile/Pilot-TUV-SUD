"""Independent storage for station employee and lane count claims.

Call initialize(conn) once per database. Transactions and connection lifetime are
owned by the caller; these functions never commit. Unknown counts are None.
"""

FIELDS = ('employees', 'lanes')
STATUSES = ('needs review', 'approved', 'rejected')
_MAX_COUNT = 2**63 - 1


def initialize(conn):
    """Create the count-claim table if needed, without committing."""
    conn.execute('''CREATE TABLE IF NOT EXISTS count_fields (
        station_id TEXT NOT NULL CHECK(length(trim(station_id)) > 0),
        field TEXT NOT NULL CHECK(field IN ('employees', 'lanes')),
        value INTEGER CHECK(value IS NULL OR (typeof(value) = 'integer' AND value >= 0)),
        evidence TEXT NOT NULL,
        source TEXT NOT NULL,
        status TEXT NOT NULL CHECK(status IN ('needs review', 'approved', 'rejected')),
        PRIMARY KEY (station_id, field)
    )''')

    conn.execute('''CREATE TABLE IF NOT EXISTS company_employee_counts (
        company_id TEXT PRIMARY KEY REFERENCES companies(id),
        value INTEGER CHECK(value IS NULL OR (typeof(value) = 'integer' AND value >= 0)),
        evidence TEXT NOT NULL, source TEXT NOT NULL,
        status TEXT NOT NULL CHECK(status IN ('needs review', 'approved', 'rejected'))
    )''')


def save_company_employees(conn, company_id, value, evidence='', source='', status='needs review'):
    _station_id(company_id)
    if value is not None and (type(value) is not int or not 0 <= value <= _MAX_COUNT):
        raise ValueError('value must be None or a nonnegative SQLite integer')
    if not isinstance(evidence, str) or not isinstance(source, str) or status not in STATUSES:
        raise ValueError('Invalid evidence, source or review status')
    conn.execute('''INSERT INTO company_employee_counts VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(company_id) DO UPDATE SET value=excluded.value, evidence=excluded.evidence,
        source=excluded.source, status=excluded.status''', (company_id, value, evidence, source, status))
    return dict(company_id=company_id, value=value, evidence=evidence, source=source, status=status)


def get_company_employees(conn, company_id):
    row = conn.execute('SELECT company_id,value,evidence,source,status FROM company_employee_counts WHERE company_id=?', (company_id,)).fetchone()
    return dict(zip(('company_id', 'value', 'evidence', 'source', 'status'), row)) if row else None


def _station_id(station_id):
    if not isinstance(station_id, str) or not station_id.strip():
        raise ValueError('station_id must be a nonempty string')


def get_fields(conn, station_id):
    """Return saved claims for a station as dictionaries, ordered by field.

    Missing fields are omitted; an explicitly unknown count has value None.
    Works regardless of the connection's row factory.
    """
    _station_id(station_id)
    rows = conn.execute('''SELECT station_id, field, value, evidence, source, status
                           FROM count_fields WHERE station_id = ? ORDER BY field''',
                        (station_id,))
    keys = ('station_id', 'field', 'value', 'evidence', 'source', 'status')
    return [dict(zip(keys, row)) for row in rows]


def save_field(conn, station_id, field, value, evidence='', source='', status='needs review'):
    """Replace one claim and return it. Value is None or a nonnegative integer.

    Evidence and source are stored as supplied; they are not independently verified.
    A replacement supplies the complete new claim, including its review status.
    """
    _station_id(station_id)
    if field not in FIELDS:
        raise ValueError('field must be employees or lanes')
    if value is not None and (type(value) is not int or not 0 <= value <= _MAX_COUNT):
        raise ValueError('value must be None or a nonnegative SQLite integer')
    if not isinstance(evidence, str) or not isinstance(source, str):
        raise ValueError('evidence and source must be strings')
    if status not in STATUSES:
        raise ValueError('invalid review status')
    conn.execute('''INSERT INTO count_fields (station_id, field, value, evidence, source, status)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(station_id, field) DO UPDATE SET
                    value=excluded.value, evidence=excluded.evidence,
                    source=excluded.source, status=excluded.status''',
                 (station_id, field, value, evidence, source, status))
    return dict(station_id=station_id, field=field, value=value, evidence=evidence,
                source=source, status=status)
