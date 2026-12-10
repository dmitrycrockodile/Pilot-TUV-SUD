import sqlite3
import unittest

import research_cases as rc


class ResearchCasesTest(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.db.row_factory = sqlite3.Row
        rc.initialize(self.db)
        self.case = rc.create_case(self.db, 'a', 'Station A')['id']
        self.source = rc.add_source(self.db, self.case, 'https://example.com/page?language=de#part',
                                    'Station A offers inspections.', 'manual', '2026-01-02', 'web', True)

    def tearDown(self):
        self.db.close()

    def test_workflow_and_history(self):
        self.assertEqual(self.source['source_ref'], 'https://example.com/page?language=de')
        finding = rc.propose_finding(self.db, self.case, self.source['id'], 'PTI', 'Yes',
                                     'offers inspections', 'station', 'manual', 'none')
        rc.review_finding(self.db, self.case, finding['id'], 'approved', 'Alice')
        rc.review_finding(self.db, self.case, finding['id'], 'rejected', 'Bob', 'Reconsidered')
        case = rc.get_case(self.db, self.case)
        self.assertEqual([d['decision'] for d in case['findings'][0]['decisions']],
                         ['approved', 'rejected'])
        self.assertEqual(case['fields']['address'], [])
        self.assertEqual(case['fields']['PTI'][0]['value'], 'Yes')
        self.assertEqual(case['sources'][0]['snapshot'], 'Station A offers inspections.')
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute('DELETE FROM research_decisions')
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE research_sources SET snapshot='changed'")

    def test_invalid_inputs_and_case_isolation(self):
        other = rc.create_case(self.db, 'b', 'Station B')['id']
        for args in [(other, self.source['id'], 'PTI', 'Yes', 'offers'),
                     (self.case, self.source['id'], 'PTI', 'Maybe', 'offers'),
                     (self.case, self.source['id'], 'PTI', 'Yes', 'invented'),
                     (self.case, self.source['id'], 'other', 'Yes', 'offers')]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                rc.propose_finding(self.db, *args, 'station', 'manual', 'none')
        finding = rc.propose_finding(self.db, self.case, self.source['id'], 'address', 'Unknown', '', 'station', 'manual', 'none')
        with self.assertRaises(ValueError):
            rc.review_finding(self.db, other, finding['id'], 'approved', 'Alice')
        for url in ('http://example.com/', 'https://localhost/', 'https://127.0.0.1/', 'https://example.com/?token=abc', 'https://user:pass@example.com/'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                rc.add_source(self.db, self.case, url, 'text', 'manual', '2026-01-02', 'web', True)
        with self.assertRaises(ValueError):
            rc.add_source(self.db, self.case, 'https://example.com', 'text', 'manual', '2026-02-30', 'web', True)
        with self.assertRaises(ValueError):
            rc.get_case(self.db, 999)

    def test_station_identity_and_rights(self):
        again = rc.get_or_create_case(self.db, 'a', 'Changed')
        self.assertEqual(again['id'], self.case)
        self.assertEqual(again['subject'], 'Station A')
        with self.assertRaises(ValueError):
            rc.add_source(self.db, self.case, 'https://example.com/', 'text', 'manual',
                          '2026-01-02', 'web', False)
        finding = rc.propose_finding(self.db, self.case, self.source['id'], 'GGA',
                                     'Unknown', '', 'station', 'provider', 'model')
        self.assertEqual(finding['ai_model'], 'model')

    def test_caller_transaction(self):
        self.db.commit()
        rc.create_case(self.db, 'temp', 'Temporary')
        self.db.rollback()
        self.assertEqual(self.db.execute('SELECT count(*) FROM research_cases').fetchone()[0], 1)


if __name__ == '__main__':
    unittest.main()
