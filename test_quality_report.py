import json
import sqlite3
import unittest

import count_fields
import quality_report


class QualityReportTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(':memory:')
        self.conn.executescript('''
            CREATE TABLE stations (id TEXT PRIMARY KEY, kind TEXT, source TEXT);
            CREATE TABLE claims (station_id TEXT, field TEXT, value TEXT, source TEXT, evidence TEXT, status TEXT);
            CREATE TABLE discovery_provenance (station_id TEXT);
            CREATE TABLE geocode_provenance (station_id TEXT);
            CREATE TABLE companies (id TEXT PRIMARY KEY);
            CREATE TABLE station_company_links (station_id TEXT, company_id TEXT);
            CREATE TABLE route_batches (station_id TEXT, mode TEXT);
        ''')
        count_fields.initialize(self.conn)

    def tearDown(self):
        self.conn.close()

    def test_empty_database(self):
        report = quality_report.generate_report(self.conn)
        self.assertEqual(report['stations']['total'], 0)
        self.assertEqual(report['claims']['PTI']['expected'], 0)
        self.assertEqual(report['route_batches'], {'total': 0, 'mock': 0, 'live': 0, 'other': 0})
        json.dumps(report)

    def test_optional_tables_and_distinct_breakdowns(self):
        self.assertIsNone(quality_report.generate_report(self.conn)['station_reviews'])
        self.assertIsNone(quality_report.generate_report(self.conn)['evidence_snapshots'])
        self.conn.executescript('''
            CREATE TABLE station_reviews (station_id TEXT, status TEXT);
            CREATE TABLE station_field_evidence (station_id TEXT, field TEXT,
                source_ref TEXT, provider TEXT);
        ''')
        self.conn.executemany('INSERT INTO stations VALUES (?, ?, ?)', [
            ('a', 'real', 'source A'), ('b', 'imported', ''),
            ('c', 'candidate', 'source A'), ('d', 'fictional', None)])
        self.conn.executemany('INSERT INTO station_reviews VALUES (?, ?)', [
            ('a', 'approved'), ('c', 'rejected'), ('orphan', 'approved')])
        self.conn.executemany('INSERT INTO claims VALUES (?, ?, ?, ?, ?, ?)', [
            ('a', 'PTI', 'Yes', 'source A', '', 'approved'),
            ('c', 'PTI', 'Unknown', '', 'note', 'needs review')])
        self.conn.executemany('INSERT INTO station_field_evidence VALUES (?, ?, ?, ?)', [
            ('a', 'PTI', 'ref', 'provider'), ('a', 'PTI', 'ref', 'provider'),
            ('d', 'custom', 'ref2', ''), ('orphan', 'PTI', 'ref', 'provider')])
        report = quality_report.generate_report(self.conn)
        self.assertEqual(report['stations']['by_kind'],
                         {'real': 1, 'imported': 1, 'candidate': 1, 'fictional': 1})
        self.assertEqual(report['station_reviews']['by_status'],
                         {'approved': 1, 'needs review': 2, 'rejected': 1})
        self.assertEqual(report['station_reviews']['by_kind']['fictional'], {'needs review': 1})
        self.assertEqual(report['source_counts']['stations'], {'source A': 2, '(missing)': 2})
        self.assertEqual(report['source_counts']['claims']['PTI'], {'source A': 1, '(missing)': 1})
        self.assertEqual(report['evidence_snapshots'], {
            'total': 3, 'stations': 2, 'by_field': {'PTI': 2, 'custom': 1},
            'by_source': {'ref': 2, 'ref2': 1},
            'by_provider': {'provider': 2, '(missing)': 1},
            'by_kind': {'real': 2, 'fictional': 1}})
        self.assertEqual(report['claims']['PTI']['with_evidence'], 1)
        json.dumps(report)

    def test_kind_coverage_and_company_counts(self):
        self.conn.executemany('INSERT INTO stations VALUES (?, ?, ?)', [
            ('r', 'real', ''), ('f', 'fictional', ''), ('i', 'imported', ''),
            ('c', 'candidate', '')])
        self.conn.executemany('INSERT INTO claims VALUES (?, ?, ?, ?, ?, ?)', [
            ('r', 'PTI', 'Yes', 'src', 'quote', 'approved'),
            ('f', 'PTI', 'Unknown', '', '', 'rejected')])
        count_fields.save_field(self.conn, 'r', 'lanes', 0, 'quote', 'src', 'approved')
        count_fields.save_field(self.conn, 'f', 'lanes', None)
        self.conn.executemany('INSERT INTO companies VALUES (?)', [('a',), ('b',)])
        count_fields.save_company_employees(self.conn, 'a', 0, 'quote', 'src', 'approved')
        count_fields.save_company_employees(self.conn, 'orphan', 8)
        report = quality_report.generate_report(self.conn)
        self.assertEqual(report['coverage_by_kind']['real']['claims']['PTI']['known'], 1)
        self.assertEqual(report['coverage_by_kind']['fictional']['claims']['PTI']['known'], 0)
        self.assertEqual(report['coverage_by_kind']['real']['count_fields']['lanes']['known'], 1)
        self.assertEqual(report['coverage_by_kind']['fictional']['count_fields']['lanes']['known'], 0)
        self.assertEqual(report['coverage_by_kind']['candidate']['claims']['GGA']['expected'], 1)
        self.assertEqual(report['company_employee_counts'], {'expected': 2, 'recorded': 1,
            'known': 1, 'with_source': 1, 'with_evidence': 1,
            'by_status': {'needs review': 0, 'approved': 1, 'rejected': 0}})
        self.conn.execute('DROP TABLE company_employee_counts')
        self.assertIsNone(quality_report.generate_report(self.conn)['company_employee_counts'])

    def test_coverage_and_modes(self):
        self.conn.executemany('INSERT INTO stations VALUES (?, ?, ?)',
                              [('a', 'candidate', ' https://example.test '), ('b', 'real', '  ')])
        self.conn.executemany('INSERT INTO claims VALUES (?, ?, ?, ?, ?, ?)', [
            ('a', 'PTI', 'Yes', 'source', 'quote', 'approved'),
            ('b', 'PTI', ' Unknown ', '', ' ', 'needs review'),
            ('a', 'SGA', 'No', '', '', 'rejected'),
            ('missing', 'GGA', 'Yes', '', '', 'approved')])
        count_fields.save_field(self.conn, 'a', 'employees', 0, 'evidence', 'source', 'approved')
        count_fields.save_field(self.conn, 'b', 'employees', None)
        self.conn.execute('INSERT INTO discovery_provenance VALUES (?)', ('a',))
        self.conn.execute('INSERT INTO geocode_provenance VALUES (?)', ('b',))
        self.conn.executemany('INSERT INTO companies VALUES (?)', [('c',), ('d',)])
        self.conn.executemany('INSERT INTO station_company_links VALUES (?, ?)', [('a', 'c'), ('b', 'c')])
        self.conn.executemany('INSERT INTO route_batches VALUES (?, ?)',
                              [('a', 'mock'), ('a', 'google'), ('b', 'unknown')])
        self.conn.row_factory = sqlite3.Row
        report = quality_report.generate_report(self.conn)
        self.assertEqual(report['stations'], {'total': 2, 'by_kind': {'candidate': 1, 'real': 1}})
        self.assertEqual(report['claims']['PTI'], {'expected': 2, 'recorded': 2, 'known': 1,
            'with_source': 1, 'with_evidence': 1,
            'by_status': {'needs review': 1, 'approved': 1, 'rejected': 0}})
        self.assertEqual(report['claims']['GGA']['recorded'], 0)
        self.assertEqual(report['count_fields']['employees']['known'], 1)
        self.assertEqual(report['count_fields']['lanes']['recorded'], 0)
        self.assertEqual(report['sources'], {'stations_with_source': 1,
            'stations_with_discovery_provenance': 1, 'stations_with_geocode_provenance': 1})
        self.assertEqual(report['companies'], {'total': 2, 'links': 2, 'linked_stations': 2, 'linked_companies': 1})
        self.assertEqual(report['route_batches'], {'total': 3, 'mock': 1, 'live': 1, 'other': 1})
        json.dumps(report)
        self.conn.rollback()
        self.assertEqual(quality_report.generate_report(self.conn)['stations']['total'], 0)


if __name__ == '__main__':
    unittest.main()
