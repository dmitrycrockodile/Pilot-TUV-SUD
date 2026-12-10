import csv
import io
import sqlite3
import unittest
import zipfile

from linked_export import export_linked_dataset

import evidence_store as store


class EvidenceStoreTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.db.executescript('''CREATE TABLE stations (id TEXT PRIMARY KEY);
            INSERT INTO stations VALUES ('s1');
            CREATE TABLE claims (station_id TEXT, field TEXT, status TEXT);
            INSERT INTO claims VALUES ('s1', 'lanes', 'approved');''')
        store.initialize(self.db)
        store.initialize(self.db)

    def tearDown(self):
        self.db.close()

    def save(self, **changes):
        args = dict(station_id='s1', field='lanes', value='4',
                    source_ref='https://example.com/page?token=secret#fragment',
                    snapshot='There are 4 lanes.', quote='4 lanes',
                    provider='manual', observed_date='2025-01-02')
        args.update(changes)
        return store.save_evidence(self.db, **args)

    def test_append_conflicts_and_preserve_decisions(self):
        first = self.save()
        second = self.save(value='5', snapshot='There are 5 lanes.', quote='5 lanes',
                           source_ref='https://example.com/other')
        self.assertNotEqual(first['id'], second['id'])
        self.assertEqual(first['source_ref'], 'https://example.com/page')
        self.assertEqual(store.list_evidence(self.db, 's1', 'lanes'), [first, second])
        self.assertEqual(store.list_evidence(self.db, 's1', 'employees'), [])
        self.assertEqual(self.db.execute('SELECT status FROM claims').fetchone()[0], 'approved')

    def test_validation(self):
        for changes in ({'station_id': 'missing'}, {'field': ''}, {'quote': 'not present'},
                        {'observed_date': '2025-02-30'}, {'observed_date': '20250102'},
                        {'source_ref': 'https://user:password@example.com/'},
                        {'source_ref': 'http://example.com/'}, {'source_ref': 'https://127.0.0.1/'},
                        {'provider': ''}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.save(**changes)
        self.assertEqual(store.list_evidence(self.db, 's1'), [])

    def test_export_includes_evidence_and_escapes_cells(self):
        self.db.execute('ALTER TABLE stations ADD COLUMN name TEXT')
        for column in ('org', 'address', 'kind', 'source'):
            self.db.execute('ALTER TABLE stations ADD COLUMN ' + column + ' TEXT')
        self.db.execute('CREATE TABLE companies (id TEXT, name TEXT, created_at TEXT)')
        self.db.execute('CREATE TABLE station_company_links (station_id TEXT, company_id TEXT, evidence_source TEXT, evidence_note TEXT, reviewed_at TEXT)')
        for column in ('proposed', 'value', 'evidence', 'source', 'checked'):
            self.db.execute('ALTER TABLE claims ADD COLUMN ' + column + ' TEXT')
        self.save(snapshot='=4 lanes', quote='4 lanes')
        with zipfile.ZipFile(io.BytesIO(export_linked_dataset(self.db))) as archive:
            rows = list(csv.DictReader(io.StringIO(archive.read('station_field_evidence.csv').decode())))
        self.assertEqual(rows[0]['snapshot'], "'=4 lanes")
        self.assertEqual(rows[0]['station_id'], 's1')

    def test_caller_transaction_and_row_factory(self):
        self.db.commit()
        self.db.row_factory = sqlite3.Row
        self.db.execute('BEGIN')
        record = self.save()
        self.assertEqual(store.list_evidence(self.db, 's1'), [record])
        self.db.rollback()
        self.assertEqual(store.list_evidence(self.db, 's1'), [])


if __name__ == '__main__':
    unittest.main()
