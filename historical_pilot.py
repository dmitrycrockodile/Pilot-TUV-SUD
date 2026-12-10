"""Import the historical 13-address pilot without treating its assertions as reviewed.

Call load(con) with an initialized application's sqlite3 connection. The caller owns
and commits the transaction. No matching or merging with existing stations occurs.
The historical records and source annotations remain available as JSON in
historical_pilot_records; they are not normalized into reviewed company links.
"""
import hashlib
import json
from pathlib import Path

DATA_FILE = Path(__file__).with_name('historical_pilot_data.json')
BATCH = 'historical-pilot-2026-11'
SERVICE_FIELDS = {
    'PTI': ('Проводит ли техосмотр',),
    'SGA': ('Оценивает ли ущерб автомобиля', 'Оценивает ли стоимость автомобиля'),
    'GGA': ('Проводит ли экспертизы для суда',),
}


def get_record(con, station_id):
    """Return preserved historical material for a station, or None."""
    row = con.execute('SELECT source_key, record_json, field_sources_json, public_source_json FROM historical_pilot_records WHERE station_id=?', (station_id,)).fetchone()
    if row is None:
        return None
    return {'source_key': row[0], 'record': json.loads(row[1]),
            'field_sources': json.loads(row[2]), 'public_source': json.loads(row[3])}


def load(con):
    """Load once, atomically; return inserted count (13 initially, 0 on repeat).

    A changed dataset or an ID collision raises ValueError, without overwriting
    existing data. A repeated load does not restore subsequently edited stations.
    """
    raw = DATA_FILE.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    data = json.loads(raw)
    records, fields, sources = (data[k] for k in ('records', 'field_sources', 'public_sources'))
    if len(records) != 13 or set(fields) != {f'station{i}' for i in range(1, 14)} or set(sources) != set(fields):
        raise ValueError('Unexpected historical dataset shape')
    # A savepoint nests safely in a caller transaction, including when it is empty.
    # BEGIN ensures RELEASE cannot commit an otherwise absent outer transaction.
    if not con.in_transaction:
        con.execute('BEGIN')
    con.execute('SAVEPOINT historical_pilot_load')
    try:
        con.execute('CREATE TABLE IF NOT EXISTS historical_pilot_batches (batch_id TEXT PRIMARY KEY, sha256 TEXT NOT NULL)')
        con.execute('''CREATE TABLE IF NOT EXISTS historical_pilot_records (
            station_id TEXT PRIMARY KEY REFERENCES stations(id), batch_id TEXT NOT NULL REFERENCES historical_pilot_batches(batch_id),
            source_key TEXT NOT NULL, record_json TEXT NOT NULL, field_sources_json TEXT NOT NULL, public_source_json TEXT NOT NULL,
            UNIQUE(batch_id, source_key))''')
        previous = con.execute('SELECT sha256 FROM historical_pilot_batches WHERE batch_id=?', (BATCH,)).fetchone()
        if previous:
            if previous[0] != digest:
                raise ValueError('Historical dataset differs from the imported batch')
            con.execute('RELEASE SAVEPOINT historical_pilot_load')
            return 0
        ids = [f'historical-pilot-{i:02d}' for i in range(1, 14)]
        if any(con.execute('SELECT 1 FROM stations WHERE id=?', (sid,)).fetchone() for sid in ids):
            raise ValueError('Historical station ID already exists; no records imported')
        con.execute('INSERT INTO historical_pilot_batches VALUES (?,?)', (BATCH, digest))
        for i, (sid, record) in enumerate(zip(ids, records), 1):
            key = f'station{i}'
            organization = next((row['value'] for row in record['rows'] if row['field'] == 'Организация, с которой работает станция'), '')
            public = sources[key]
            con.execute('INSERT INTO stations (id,name,org,address,kind,source) VALUES (?,?,?,?,?,?)',
                        (sid, record['sheet'], organization, record['address'], 'historical', public.get('url') or ''))
            con.execute('INSERT INTO station_reviews (station_id,status) VALUES (?,?)', (sid, 'needs review'))
            coordinates = record.get('coordinates')
            if coordinates is not None:
                lat, lng = coordinates
                if not (-90 <= lat <= 90 and -180 <= lng <= 180):
                    raise ValueError('Invalid historical coordinates')
                con.execute('INSERT INTO station_coordinates (station_id,lat,lng) VALUES (?,?,?)', (sid, lat, lng))
            for claim, names in SERVICE_FIELDS.items():
                matching = [row for row in record['rows'] if row['field'] in names]
                affirmative = next ( (row for row in matching if row.get('value') == 'Да'), None)
                proposed = 'Yes' if affirmative else 'Unknown'
                # The historic text is an assertion, not a quotation from the source.
                evidence = ('Historical field: ' + affirmative['field'] + ' = Да. ' + affirmative.get('note', '')) if affirmative else ''
                source = (affirmative.get('url') or '') if affirmative else ''
                con.execute('INSERT INTO claims (station_id,field,proposed,value,evidence,source,checked,status) VALUES (?,?,?,?,?,?,?,?)',
                            (sid, claim, proposed, 'Unknown', evidence, source, '', 'needs review'))
            con.execute('INSERT INTO historical_pilot_records VALUES (?,?,?,?,?,?)',
                        (sid, BATCH, key, json.dumps(record, ensure_ascii=False),
                         json.dumps(fields[key], ensure_ascii=False), json.dumps(public, ensure_ascii=False)))
        con.execute('RELEASE SAVEPOINT historical_pilot_load')
        return len(records)
    except Exception:
        con.execute('ROLLBACK TO SAVEPOINT historical_pilot_load')
        con.execute('RELEASE SAVEPOINT historical_pilot_load')
        raise
