import json
import sqlite3
import unittest

import historical_pilot


class HistoricalPilotTest(unittest.TestCase):
    def setUp(self):
        self.con = sqlite3.connect(':memory:')
        self.con.execute('PRAGMA foreign_keys=ON')
        self.con.executescript('''
            CREATE TABLE stations (id TEXT PRIMARY KEY, name TEXT NOT NULL, org TEXT NOT NULL, address TEXT NOT NULL, kind TEXT NOT NULL, source TEXT NOT NULL);
            CREATE TABLE station_reviews (station_id TEXT PRIMARY KEY REFERENCES stations(id), status TEXT NOT NULL);
            CREATE TABLE station_coordinates (station_id TEXT PRIMARY KEY REFERENCES stations(id), lat REAL NOT NULL, lng REAL NOT NULL);
            CREATE TABLE claims (station_id TEXT NOT NULL REFERENCES stations(id), field TEXT NOT NULL, proposed TEXT NOT NULL, value TEXT NOT NULL, evidence TEXT NOT NULL, source TEXT NOT NULL, checked TEXT NOT NULL, status TEXT NOT NULL, PRIMARY KEY(station_id,field));
        ''')

    def tearDown(self):
        self.con.close()

    def test_preserves_originals_and_is_idempotent(self):
        data = json.loads(historical_pilot.DATA_FILE.read_text())
        self.assertEqual(historical_pilot.load(self.con), 13)
        self.assertEqual(historical_pilot.load(self.con), 0)
        self.assertEqual(self.con.execute('SELECT count(*) FROM stations').fetchone()[0], 13)
        self.assertEqual(self.con.execute("SELECT count(*) FROM station_reviews WHERE status='needs review'").fetchone()[0], 13)
        rows = self.con.execute('SELECT source_key,record_json,field_sources_json,public_source_json FROM historical_pilot_records ORDER BY station_id').fetchall()
        for i, (key, record, fields, source) in enumerate(rows):
            self.assertEqual(json.loads(record), data['records'][i])
            self.assertEqual(json.loads(fields), data['field_sources'][key])
            self.assertEqual(json.loads(source), data['public_sources'][key])
        self.assertEqual(self.con.execute("SELECT count(*) FROM stations WHERE kind='historical'").fetchone()[0], 13)
        self.assertEqual(self.con.execute('SELECT count(*) FROM station_coordinates').fetchone()[0], 13)
        self.assertEqual(self.con.execute("SELECT count(*) FROM claims WHERE value='Unknown' AND status='needs review' AND checked=''").fetchone()[0], 39)
        self.assertEqual(self.con.execute("SELECT proposed FROM claims WHERE station_id='historical-pilot-01' AND field='SGA'").fetchone()[0], 'Yes')
        self.assertEqual(self.con.execute("SELECT proposed FROM claims WHERE station_id='historical-pilot-01' AND field='GGA'").fetchone()[0], 'Unknown')
        self.assertEqual(historical_pilot.get_record(self.con, 'historical-pilot-01')['record'], data['records'][0])
        self.assertIsNone(historical_pilot.get_record(self.con, 'missing'))
        self.con.rollback()
        self.assertEqual(self.con.execute('SELECT count(*) FROM stations').fetchone()[0], 0)

    def test_collision_does_not_overwrite(self):
        self.con.execute("INSERT INTO stations VALUES ('historical-pilot-05','existing','','','real','')")
        with self.assertRaises(ValueError):
            historical_pilot.load(self.con)
        self.assertEqual(self.con.execute('SELECT name FROM stations').fetchone()[0], 'existing')
        self.assertEqual(self.con.execute('SELECT count(*) FROM stations').fetchone()[0], 1)

    def test_existing_seed_is_not_merged(self):
        self.con.execute("INSERT INTO stations VALUES ('real1','seed','','Kirchmeierstraße 20, 93051 Regensburg','real','')")
        historical_pilot.load(self.con)
        self.assertEqual(self.con.execute('SELECT count(*) FROM stations').fetchone()[0], 14)
        self.assertEqual(self.con.execute("SELECT name FROM stations WHERE id='real1'").fetchone()[0], 'seed')


if __name__ == '__main__':
    unittest.main()
