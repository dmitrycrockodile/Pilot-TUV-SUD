import unittest
import http.client
import json
import threading
from unittest.mock import Mock, patch

import server

import profile_enrichment


class EnrichmentTests(unittest.TestCase):
    def test_exact_quote_and_count_classification(self):
        text = 'At least 3 lanes. The operator has about 20 employees. Generic inspection service.'
        raw = {
            'lanes': {'value': 3, 'status': 'minimum', 'evidence': 'At least 3 lanes.', 'scope': 'station', 'date': None},
            'employees': {'value': 20, 'status': 'estimate', 'evidence': 'The operator has about 20 employees.', 'scope': 'operator', 'date': None},
            'PTI': {'value': 'Yes', 'status': 'reported', 'evidence': 'invented', 'scope': 'station', 'date': None},
        }
        rows = {r['field']: r for r in profile_enrichment.extract(text, Mock(return_value=raw))}
        self.assertEqual(rows['lanes']['kind'], 'minimum')
        self.assertEqual(rows['employees']['kind'], 'estimate')
        self.assertEqual(rows['PTI']['kind'], 'unknown')
        self.assertTrue(all(r['review_required'] and not r['approved'] for r in rows.values()))

    def test_generic_text_and_unsupported_metadata_fail_closed(self):
        text = 'We inspect cars at 3 locations.'
        raw = {'lanes': {'value': 3, 'status': 'minimum', 'evidence': text, 'scope': 'station', 'date': None},
               'employees': {'value': 3, 'status': 'reported', 'evidence': text, 'scope': 'operator', 'date': '2025'}}
        rows = {r['field']: r for r in profile_enrichment.extract(text, lambda _: raw)}
        self.assertEqual(rows['lanes']['kind'], 'unknown')
        self.assertEqual(rows['employees']['kind'], 'unknown')

    def test_endpoint_requires_explicit_consent_and_url(self):
        httpd = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        conn = http.client.HTTPConnection('127.0.0.1', httpd.server_port)
        self.addCleanup(conn.close)
        def request(body):
            conn.request('POST', '/api/discovery/enrich', json.dumps(body),
                         {'Host': f'127.0.0.1:{server.PORT}', 'Content-Type': 'application/json'})
            response = conn.getresponse()
            return response.status, json.loads(response.read())
        with patch.object(server, 'collect_url', return_value={'url': 'https://example.com/', 'text': 'Public text'}) as collect, \
             patch.object(server, 'research_provider', return_value=('mock-model', lambda prompt: '{}')) as provider:
            self.assertEqual(request({'url': 'https://example.com/', 'consent': True})[0], 400)
            self.assertEqual(request({'consent': True, 'rights_confirmed': True})[0], 400)
            collect.assert_not_called()
            provider.assert_not_called()
            status, result = request({'url': 'https://example.com/', 'consent': True, 'rights_confirmed': True})
            self.assertEqual(status, 200)
            self.assertEqual(result['source_url'], 'https://example.com/')
            self.assertEqual(result['provider'], 'omnirouter')
            self.assertTrue(all(item['kind'] == 'unknown' for item in result['findings']))
            collect.assert_called_once_with('https://example.com/', allowed_url=profile_enrichment.allowed_source)

    def test_rejects_dates_ranges_negations_and_unsupported_services(self):
        examples = [('In 2024 we had 10 employees', 2024),
                    ('between 10 and 20 employees', 20),
                    ('not 10 employees', 10),
                    ('10-20 employees', 20)]
        for text, value in examples:
            raw = {'employees': {'value': value, 'status': 'reported', 'evidence': text, 'scope': 'operator', 'date': None},
                   'PTI': {'value': 'Yes', 'status': 'reported', 'evidence': text, 'scope': 'station', 'date': None}}
            rows = {r['field']: r for r in profile_enrichment.extract(text, lambda _: raw)}
            self.assertEqual(rows['employees']['kind'], 'unknown')
            self.assertEqual(rows['PTI']['kind'], 'unknown')

    def test_google_sources_and_non_integer_numbers(self):
        self.assertFalse(profile_enrichment.allowed_source('https://maps.google.de/maps'))
        self.assertFalse(profile_enrichment.allowed_source('https://maps.google.com/'))
        self.assertTrue(profile_enrichment.allowed_source('https://example.com/'))
        for text, value in [('Es gibt 3,5 Mitarbeiter', 3), ('Es gibt zehn Mitarbeiter', 10), ('Es gibt 30 Mitarbeiter', 3)]:
            row = {'employees': {'value': value, 'status': 'reported', 'evidence': text, 'scope': 'operator', 'date': None}}
            self.assertEqual(profile_enrichment.extract(text, lambda _: row)[0]['kind'], 'unknown')

    def test_malformed_output_is_unknown(self):
        rows = profile_enrichment.extract('Public text', lambda _: 'not json')
        self.assertTrue(all(row['kind'] == 'unknown' for row in rows))


if __name__ == '__main__':
    unittest.main()
