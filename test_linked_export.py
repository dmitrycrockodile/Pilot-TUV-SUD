import csv
import io
import json
import sqlite3
import unittest
import zipfile

from linked_export import export_linked_dataset


class LinkedExportTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.db.executescript('''
            CREATE TABLE stations (id TEXT, name TEXT, org TEXT, address TEXT, kind TEXT, source TEXT);
            CREATE TABLE companies (id TEXT, name TEXT, created_at TEXT);
            CREATE TABLE station_company_links (station_id TEXT, company_id TEXT, evidence_source TEXT, evidence_note TEXT, reviewed_at TEXT);
            CREATE TABLE claims (station_id TEXT, field TEXT, proposed TEXT, value TEXT, evidence TEXT, source TEXT, checked TEXT, status TEXT);
            CREATE TABLE nearby_businesses (id TEXT, name TEXT, category TEXT, address TEXT, lat REAL, lng REAL);
            CREATE TABLE route_batches (id TEXT, station_id TEXT, mode TEXT, created_at TEXT);
            CREATE TABLE route_batch_results (batch_id TEXT, position INTEGER, business_id TEXT, result_json TEXT);
            CREATE TABLE mock_routes (station_id TEXT, name TEXT, category TEXT, minutes INTEGER, distance REAL);
        ''')
        self.addCleanup(self.db.close)

    def read_archive(self):
        with zipfile.ZipFile(io.BytesIO(export_linked_dataset(self.db))) as archive:
            return {name: list(csv.DictReader(io.StringIO(archive.read(name).decode('utf-8')))) for name in archive.namelist() if name.endswith('.csv')}

    def test_relationships_routes_and_safe_cells(self):
        self.db.execute('INSERT INTO stations VALUES (?,?,?,?,?,?)', ('s', ' =1+1', 'Org', 'address', 'imported', ''))
        self.db.execute('INSERT INTO companies VALUES (?,?,?)', ('c', 'Company', 'now'))
        self.db.execute('INSERT INTO station_company_links VALUES (?,?,?,?,?)', ('s', 'c', 'url', '@note', 'now'))
        self.db.execute('INSERT INTO nearby_businesses VALUES (?,?,?,?,?,?)', ('b', 'Biz', 'Cat', 'Addr', -3, 2))
        self.db.execute('INSERT INTO route_batches VALUES (?,?,?,?)', ('r', 's', 'mock', 'now'))
        self.db.execute('INSERT INTO route_batch_results VALUES (?,?,?,?)', ('r', 0, 'b', json.dumps({'route': {'provider': 'Mock offline estimate', 'seconds': 12}})))
        self.db.execute('INSERT INTO route_batch_results VALUES (?,?,?,?)', ('r', 1, 'b', json.dumps({'error': '=bad'})))
        self.db.execute('INSERT INTO mock_routes VALUES (?,?,?,?,?)', ('s', 'Example', 'fictional', 1, 2))
        rows = self.read_archive()
        self.assertEqual(rows['stations.csv'][0]['name'], "' =1+1")
        self.assertEqual(rows['station_company_links.csv'][0]['evidence_note'], "'@note")
        self.assertEqual(rows['station_company_links.csv'][0]['company_id'], 'c')
        self.assertEqual(rows['nearby_businesses.csv'][0]['lat'], '-3.0')
        self.assertEqual(rows['route_batches.csv'][0]['mode'], 'mock')
        self.assertEqual(rows['route_batch_results.csv'][0]['provider'], 'Mock offline estimate')
        self.assertEqual(rows['route_batch_results.csv'][1]['error'], "'=bad")
        self.assertEqual(rows['mock_routes.csv'][0]['data_status'], 'fictional mock example')
        self.assertEqual(rows['discovery_provenance.csv'], [])
        self.assertTrue(self.db.in_transaction)
        self.db.rollback()
        self.assertEqual(self.db.execute('SELECT count(*) FROM stations').fetchone()[0], 0)

    def test_pilot_classification_and_company_counts(self):
        self.db.execute('CREATE TABLE station_whitespot (station_id TEXT, classification TEXT)')
        self.db.execute('CREATE TABLE company_employee_counts (company_id TEXT, value INTEGER, evidence TEXT, source TEXT, status TEXT)')
        self.db.execute('INSERT INTO station_whitespot VALUES (?,?)', ('s', 'A'))
        self.db.execute('INSERT INTO company_employee_counts VALUES (?,?,?,?,?)', ('c', 4, 'team page', 'https://example.com', 'approved'))
        rows = self.read_archive()
        self.assertEqual(rows['station_whitespot.csv'][0]['classification'], 'A')
        self.assertEqual(rows['company_employee_counts.csv'][0]['value'], '4')

    def test_invalid_results_and_row_factory(self):
        self.db.row_factory = sqlite3.Row
        self.db.execute('INSERT INTO route_batch_results VALUES (?,?,?,?)', ('r', 0, 'b', 'not json'))
        self.assertEqual(self.read_archive()['route_batch_results.csv'][0]['result_status'], 'invalid_result')
        self.assertIs(self.db.row_factory, sqlite3.Row)

    def test_historical_routes_export_with_legacy_schema(self):
        import historical_routes
        with zipfile.ZipFile(io.BytesIO(export_linked_dataset(self.db))) as archive:
            data = json.loads(archive.read('historical_routes.json'))
        self.assertEqual(data['results'], historical_routes.load_historical_routes())
        self.assertEqual(len(data['results']), 27)
        self.assertEqual({r['target'] for r in data['results']}, {'HAS4', 'Brettner', 'Hertel'})
        self.assertTrue(all(r['direction'] == 'target_to_station' for r in data['results']))
        self.assertIn('no live traffic', data['provenance'])
        self.assertIn('Not a complete search', data['provenance'])

    def test_missing_required_table(self):
        self.db.execute('DROP TABLE companies')
        with self.assertRaisesRegex(ValueError, 'companies'):
            export_linked_dataset(self.db)


if __name__ == '__main__':
    unittest.main()
