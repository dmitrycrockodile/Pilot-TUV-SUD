import csv
import http.client
import io
import json
import threading
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import server


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_db = server.DB
        server.DB = Path(self.tmp.name) / 'test.sqlite3'
        server.initialize()

    def tearDown(self):
        server.DB = self.old_db
        self.tmp.cleanup()

    def test_ai_review_and_removed_research_endpoints(self):
        httpd = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        conn = http.client.HTTPConnection('127.0.0.1', httpd.server_port)
        self.addCleanup(conn.close)
        headers = {'Host': f'127.0.0.1:{server.PORT}', 'Content-Type': 'application/json'}
        def request(method, path, body=None):
            conn.request(method, path, json.dumps(body) if body is not None else None, headers)
            response = conn.getresponse()
            return response.status, json.loads(response.read())
        candidate = {'name': 'Example', 'address': 'Address', 'lat': 49, 'lng': 12}
        result = {'fields': {}, 'warning': 'terms not cleared'}
        with server.connect() as con:
            before = list(con.iterdump())
        with patch.object(server.places_review, 'review', return_value=result) as ground:
            for consent in (False, 1, 'true', None):
                self.assertEqual(request('POST', '/api/discovery/ai-review', {'candidate': candidate, 'consent': consent})[0], 400)
            for coords in ({'lat': True, 'lng': 12}, {'lat': 91, 'lng': 12}, {'lat': 1, 'lng': None}):
                self.assertEqual(request('POST', '/api/discovery/ai-review', {'candidate': {**candidate, **coords}, 'consent': True})[0], 400)
            ground.assert_not_called()
            self.assertEqual(request('POST', '/api/discovery/ai-review', {'candidate': candidate, 'consent': True})[0], 400)
            ground.assert_not_called()
            status, actual = request('POST', '/api/discovery/ai-review', {'candidate': candidate, 'consent': True, 'terms_confirmed': True})
            self.assertEqual((status, actual), (200, result))
            ground.side_effect = OSError('secret')
            status, error = request('POST', '/api/discovery/ai-review', {'candidate': candidate, 'consent': True, 'terms_confirmed': True})
            self.assertEqual(status, 502)
            self.assertNotIn('secret', error['error'])
            self.assertEqual(request('GET', '/api/research/case?station_id=real1')[0], 404)
            for path in ('source', 'analyze', 'decision'):
                self.assertEqual(request('POST', '/api/research/' + path, {})[0], 404)
        with server.connect() as con:
            self.assertEqual(list(con.iterdump()), before)

    def test_research_case_locks_station_identity(self):
        station_id = 'real1'
        server.edit_station({'station_id': station_id, 'name': 'Updated before research', 'org': 'Updated org', 'address': 'Updated address'})
        with server.connect() as con:
            before = dict(con.execute('SELECT * FROM stations WHERE id=?', (station_id,)).fetchone())
            case = server.research_cases.get_or_create_case(con, station_id, before['name'])
            self.assertEqual(case['subject'], before['name'])
        for field in ('name', 'org', 'address'):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'research case exists'):
                server.edit_station({'station_id': station_id, field: 'changed', 'review_status': 'approved'})
        with server.connect() as con:
            self.assertEqual(dict(con.execute('SELECT * FROM stations WHERE id=?', (station_id,)).fetchone()), before)
            self.assertIsNone(con.execute('SELECT status FROM station_reviews WHERE station_id=?', (station_id,)).fetchone())
        server.edit_station({'station_id': station_id, 'name': before['name'], 'review_status': 'approved'})
        with server.connect() as con:
            self.assertEqual(con.execute('SELECT status FROM station_reviews WHERE station_id=?', (station_id,)).fetchone()[0], 'approved')
        server.edit_station({'station_id': 's1', 'name': 'Other station'})

    def test_historical_seed_and_routes(self):
        with server.connect() as con:
            self.assertEqual(con.execute("SELECT count(*) FROM stations WHERE kind='historical'").fetchone()[0], 13)
            self.assertEqual(con.execute("SELECT count(*) FROM claims WHERE station_id LIKE 'historical-pilot-%' AND status='needs review'").fetchone()[0], 39)
            record = server.historical_pilot.get_record(con, 'historical-pilot-01')
            self.assertEqual(record['record']['address'], 'Kirchmeierstraße 20, 93051 Regensburg')
        routes = server.historical_routes.load_historical_routes('HAS4')
        self.assertEqual(len(routes), 9)
        self.assertTrue(all(r['direction'] == 'target_to_station' for r in routes))
        self.assertTrue(all(r['within_15_minutes'] == (r['seconds'] <= 900) for r in routes))

    def test_historical_identity_is_immutable(self):
        station_id = 'historical-pilot-01'
        with server.connect() as con:
            before = dict(con.execute('SELECT * FROM stations WHERE id=?', (station_id,)).fetchone())
        for field in ('name', 'org', 'address'):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'immutable'):
                server.edit_station({'station_id': station_id, field: 'changed', 'review_status': 'approved'})
        with server.connect() as con:
            self.assertEqual(dict(con.execute('SELECT * FROM stations WHERE id=?', (station_id,)).fetchone()), before)
            self.assertEqual(con.execute('SELECT status FROM station_reviews WHERE station_id=?', (station_id,)).fetchone()[0], 'needs review')
        server.edit_station({'station_id': station_id, 'review_status': 'approved'})
        with server.connect() as con:
            self.assertEqual(con.execute('SELECT status FROM station_reviews WHERE station_id=?', (station_id,)).fetchone()[0], 'approved')

    def test_historical_mismatch_preserves_existing_data(self):
        company = server.create_company('Preserved')
        with server.connect() as con:
            con.execute('UPDATE historical_pilot_batches SET sha256=?', ('different',))
        with self.assertRaisesRegex(ValueError, 'differs from the imported batch'):
            server.initialize()
        with server.connect() as con:
            self.assertEqual(con.execute('SELECT sha256 FROM historical_pilot_batches').fetchone()[0], 'different')
            self.assertEqual(con.execute('SELECT count(*) FROM historical_pilot_records').fetchone()[0], 13)
            self.assertIsNotNone(con.execute('SELECT id FROM companies WHERE id=?', (company['id'],)).fetchone())

    def test_import_preview_endpoint(self):
        httpd = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        conn = http.client.HTTPConnection('127.0.0.1', httpd.server_port)
        self.addCleanup(conn.close)
        headers = {'Host': f'127.0.0.1:{server.PORT}', 'Content-Type': 'application/json'}
        def request(body):
            conn.request('POST', '/api/import/preview', json.dumps(body), headers)
            response = conn.getresponse()
            return response.status, json.loads(response.read())
        columns = {'id': 'ID', 'name': 'Name', 'address': 'Address', 'lat': 'Lat', 'lng': 'Lng'}
        body = {'type': 'stations', 'csv': 'ID,Name,Address,Lat,Lng\na,Station,Street,49,12\n', 'columns': columns, 'constants': {'org': 'Org'}}
        status, result = request(body)
        self.assertEqual(status, 200)
        self.assertEqual(result['errors'], [])
        self.assertEqual(result['rows'][0]['org'], 'Org')
        self.assertNotIn('a', [s['id'] for s in server.records()])
        self.assertEqual(server.import_csv('stations', result['csv'])['imported'], 1)
        status, invalid = request({**body, 'csv': body['csv'].replace(',49,12', ',91,12')})
        self.assertEqual(status, 200)
        self.assertIsNone(invalid['csv'])
        self.assertEqual(invalid['errors'][0]['field'], 'lat')
        self.assertEqual(request({**body, 'columns': {}})[0], 400)
        self.assertEqual(request({**body, 'xlsx': 'data'})[0], 400)
        with patch.object(server, 'xlsx_to_csv', return_value=body['csv']) as convert:
            xlsx_body = {k: v for k, v in body.items() if k != 'csv'}
            xlsx_body['xlsx'] = 'encoded'
            self.assertEqual(request(xlsx_body)[1]['rows'], result['rows'])
            convert.assert_called_once_with('encoded')

    def test_existing_database_migrates_without_losing_data(self):
        company = server.create_company('Legacy')
        with server.connect() as con:
            con.execute('DROP TABLE station_whitespot')
            con.execute('DROP TABLE company_employee_counts')
            con.execute("UPDATE stations SET name='Legacy station' WHERE id='real1'")
        server.initialize()
        server.initialize()
        self.assertEqual(next(s for s in server.records() if s['id'] == 'real1')['name'], 'Legacy station')
        self.assertIsNone(next(s for s in server.records() if s['id'] == 'real1')['whitespot_classification'])
        self.assertEqual(server.list_companies()[0]['id'], company['id'])
        self.assertIsNone(server.list_companies()[0]['employee_count'])

    def test_missing_credentials_never_calls_network(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(server, 'post_provider') as provider:
            with self.assertRaises(RuntimeError): server.extract_openrouter('test')
            with self.assertRaises(RuntimeError): server.google_route({}, {})
            provider.assert_not_called()

    def test_extraction_checks_exact_evidence(self):
        response = {'choices': [{'message': {'content': json.dumps({'PTI': {'value': 'Yes', 'evidence': 'vehicle inspection'}, 'SGA': {'value': 'Unknown', 'evidence': ''}, 'GGA': {'value': 'Unknown', 'evidence': ''}})}}]}
        with patch.dict(os.environ, {'OPENROUTER_API_KEY':'test', 'OPENROUTER_MODEL':'test'}), patch.object(server, 'post_provider', return_value=response):
            self.assertEqual(server.extract_openrouter('vehicle inspection available')[0]['value'], 'Yes')
            with self.assertRaises(ValueError): server.extract_openrouter('different source')

    def test_route_and_persistence(self):
        with patch.dict(os.environ, {'GOOGLE_MAPS_API_KEY':'test'}), patch.object(server, 'post_provider', return_value={'routes':[{'duration':'125s', 'distanceMeters':1000}]}):
            result = server.google_route({'lat':49, 'lng':12}, {'lat':49.1, 'lng':12.1})
            self.assertEqual(result['seconds'], 125)
            with self.assertRaises(ValueError): server.google_route({'lat':100, 'lng':12}, {'lat':49, 'lng':12})
        with server.connect() as con: con.execute("UPDATE claims SET value='No',status='approved' WHERE station_id='real1' AND field='PTI'")
        self.assertEqual(server.records()[0]['claims'][0]['status'], 'approved')

    def test_claim_value_change_clears_current_provenance_but_keeps_history(self):
        httpd = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        conn = http.client.HTTPConnection('127.0.0.1', httpd.server_port)
        self.addCleanup(conn.close)
        headers = {'Host': f'127.0.0.1:{server.PORT}', 'Content-Type': 'application/json'}
        with server.connect() as con:
            old = dict(con.execute("SELECT * FROM claims WHERE station_id='real1' AND field='PTI'").fetchone())
            server.evidence_store.save_evidence(con, 'real1', 'PTI', old['value'], 'https://example.com/', 'quoted text', 'quoted', 'manual', '2026-01-01')
        def update(value, status):
            conn.request('POST', '/api/claim', json.dumps({'station': 'real1', 'field': 'PTI', 'value': value, 'status': status}), headers)
            response = conn.getresponse()
            response.read()
            self.assertEqual(response.status, 200)
        update(old['value'], 'approved')
        with server.connect() as con:
            unchanged = dict(con.execute("SELECT * FROM claims WHERE station_id='real1' AND field='PTI'").fetchone())
        self.assertEqual(unchanged['evidence'], old['evidence'])
        self.assertEqual(unchanged['status'], 'approved')
        update('No' if old['value'] != 'No' else 'Yes', 'approved')
        with server.connect() as con:
            claim = dict(con.execute("SELECT * FROM claims WHERE station_id='real1' AND field='PTI'").fetchone())
            history = server.evidence_store.list_evidence(con, 'real1', 'PTI')
        self.assertEqual((claim['evidence'], claim['source'], claim['checked'], claim['status']), ('', '', '', 'needs review'))
        self.assertEqual(claim['proposed'], old['proposed'])
        self.assertEqual((history[0]['value'], history[0]['quote']), (old['value'], 'quoted'))
        update(claim['value'], 'approved')
        with server.connect() as con:
            self.assertEqual(con.execute("SELECT status FROM claims WHERE station_id='real1' AND field='PTI'").fetchone()[0], 'approved')

    def test_station_identity_change_forces_review(self):
        for field in ('name', 'org', 'address'):
            for supplied in ('approved', 'rejected', 'needs review'):
                with self.subTest(field=field, supplied=supplied):
                    server.edit_station({'station_id': 'real1', 'review_status': 'approved'})
                    server.edit_station({'station_id': 'real1', field: field + supplied, 'review_status': supplied})
                    station = next(s for s in server.records() if s['id'] == 'real1')
                    self.assertEqual(station['review_status'], 'needs review')
                    self.assertEqual(station['edit_history'][-1]['changes']['review_status'], {'old': 'approved', 'new': 'needs review'})
        station = next(s for s in server.records() if s['id'] == 'real1')
        server.edit_station({'station_id': 'real1', 'name': station['name'], 'review_status': 'approved'})
        self.assertEqual(next(s for s in server.records() if s['id'] == 'real1')['review_status'], 'approved')

    def test_import_validation_and_atomicity(self):
        stations = 'id,name,org,address,lat,lng\na,Station,Org,Address,49,12\n'
        self.assertEqual(server.import_csv('stations', stations)['imported'], 1)
        self.assertEqual(next(x for x in server.records() if x['id'] == 'a')['coordinates'], {'lat': 49, 'lng': 12})
        with self.assertRaises(ValueError):
            server.import_csv('stations', 'id,name,org,address,lat,lng\nb,B,O,A,49,12\na,A,O,A,49,12\n')
        self.assertNotIn('b', [x['id'] for x in server.records()])
        for bad in ('nan', '91', 'not-a-number'):
            with self.assertRaises(ValueError):
                server.import_csv('stations', f'id,name,org,address,lat,lng\nx,X,O,A,{bad},12\n')
        with self.assertRaises(ValueError): server.import_csv('businesses', 'id,name\nx,X\n')

    def test_batch_routes_and_business_persistence(self):
        server.import_csv('stations', 'id,name,org,address,lat,lng\na,Station,Org,Address,49,12\n')
        server.import_csv('businesses', 'id,name,category,address,lat,lng\nb,Business,Workshop,Address,49.1,12.1\nc,Other,Shop,Address,49.2,12.2\n')
        server.initialize()
        with server.connect() as con:
            self.assertEqual(con.execute('SELECT count(*) FROM nearby_businesses').fetchone()[0], 2)
        with patch.object(server, 'post_provider', side_effect=AssertionError('network forbidden')):
            result = server.batch_routes('a', ['b'], 'mock')
            self.assertEqual(result['mode'], 'mock')
            self.assertEqual(result['results'][0]['route']['provider'], 'Mock offline estimate')
        with patch.object(server, 'google_route', side_effect=[{'provider': 'Google Routes'}, ValueError('failed')]) as route:
            result = server.batch_routes('a', ['b', 'c'], 'google')
            self.assertEqual(route.call_count, 2)
            self.assertIn('error', result['results'][1])
        self.assertEqual(result['results'][0]['route']['origin'], {'lat': 49, 'lng': 12})
        self.assertEqual(result['results'][0]['route']['destination'], {'lat': 49.1, 'lng': 12.1})
        self.assertEqual(result['results'][1]['destination'], {'lat': 49.2, 'lng': 12.2})
        with server.connect() as con:
            con.execute("UPDATE station_coordinates SET lat=50 WHERE station_id='a'")
            con.execute("UPDATE nearby_businesses SET lat=51 WHERE id='b'")
        server.initialize()
        self.assertEqual(server.get_route_batch(result['batch_id']), result)
        with server.connect() as con:
            con.execute("INSERT INTO route_batches VALUES ('legacy','a','mock','old')")
            con.execute("INSERT INTO route_batch_results VALUES ('legacy',0,'b',?)", (json.dumps({'business_id': 'b', 'route': {'provider': 'old'}}),))
        self.assertEqual(server.get_route_batch('legacy')['results'][0]['route'], {'provider': 'old'})
        with self.assertRaises(ValueError): server.batch_routes('a', ['missing'], 'mock')
        with self.assertRaises(ValueError): server.batch_routes('a', ['b', 'b'], 'mock')

    def test_company_matching_endpoints_and_persistence(self):
        server.import_csv('stations', 'id,name,org,address,lat,lng\na,Acme GmbH,Other,Address,49,12\n')
        server.import_csv('businesses', 'id,name,category,address,lat,lng\nb,ACME-GmbH,Shop,Elsewhere,49,12\nc,Acme GmbH,Shop,Address,49,12\nd,Acme,Shop,Address,49,12\n')
        httpd = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        conn = http.client.HTTPConnection('127.0.0.1', httpd.server_port)
        self.addCleanup(conn.close)
        headers = {'Host': f'127.0.0.1:{server.PORT}', 'Content-Type': 'application/json'}
        def request(method, path, body=None):
            conn.request(method, path, json.dumps(body) if body is not None else None, headers)
            response = conn.getresponse()
            return response.status, json.loads(response.read())
        with patch.object(server, 'post_provider', side_effect=AssertionError('network forbidden')):
            status, data = request('GET', '/api/company-matches?station_id=a')
            self.assertEqual(status, 200)
            self.assertEqual([x['id'] for x in data['candidates']], ['b', 'c'])
            self.assertTrue(all(x['decision'] is None for x in data['candidates']))
            for business, decision in [('b', 'approved'), ('c', 'rejected')]:
                status, _ = request('POST', '/api/company-matches/decision', {'station_id': 'a', 'business_id': business, 'decision': decision})
                self.assertEqual(status, 200)
            server.initialize()
            _, data = request('GET', '/api/company-matches?station_id=a')
            self.assertEqual([x['decision'] for x in data['candidates']], ['approved', 'rejected'])
            self.assertEqual(request('POST', '/api/company-matches/decision', {'station_id': 'a', 'business_id': 'b', 'decision': 'rejected'})[0], 200)
            self.assertEqual(request('GET', '/api/company-matches?station_id=a')[1]['candidates'][0]['decision'], 'rejected')
            self.assertEqual(request('GET', '/api/company-matches?station_id=missing')[0], 404)
            self.assertEqual(request('GET', '/api/company-matches')[0], 400)
            self.assertEqual(request('POST', '/api/company-matches/decision', {'station_id': 'a', 'business_id': 'missing', 'decision': 'approved'})[0], 404)
            self.assertEqual(request('POST', '/api/company-matches/decision', {'station_id': 'a', 'business_id': 'b', 'decision': 'maybe'})[0], 400)
            self.assertEqual(len(server.records()), 18)
            with server.connect() as con:
                self.assertEqual(con.execute('SELECT count(*) FROM nearby_businesses').fetchone()[0], 3)

    def test_dedicated_companies_and_reviewed_station_links(self):
        server.import_csv('stations', 'id,name,org,address,lat,lng\na,Acme,Acme,Address,49,12\nb,Acme,Acme,Other,49,12\n')
        httpd = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        conn = http.client.HTTPConnection('127.0.0.1', httpd.server_port)
        self.addCleanup(conn.close)
        headers = {'Host': f'127.0.0.1:{server.PORT}', 'Content-Type': 'application/json'}
        def request(method, path, body=None):
            conn.request(method, path, json.dumps(body) if body is not None else None, headers)
            response = conn.getresponse()
            return response.status, json.loads(response.read())
        self.assertEqual(request('GET', '/api/companies'), (200, []))
        self.assertEqual(request('POST', '/api/companies', {'name': '  '})[0], 400)
        status, company = request('POST', '/api/companies', {'name': ' Acme '})
        self.assertEqual(status, 201)
        self.assertEqual(company['name'], 'Acme')
        self.assertEqual(request('GET', '/api/companies')[1][0]['stations'], [])
        self.assertEqual(request('GET', '/api/companies')[1][0]['linked_station_count'], 0)
        self.assertIsNone(request('GET', '/api/companies')[1][0]['employee_count'])
        for invalid in (-1, True, 1.5, '3', 2**63):
            self.assertEqual(request('POST', '/api/company-employee-count', {'company_id': company['id'], 'value': invalid})[0], 400)
        self.assertEqual(request('POST', '/api/company-employee-count', {'company_id': 'missing', 'value': 0})[0], 404)
        self.assertEqual(request('POST', '/api/company-employee-count', {'company_id': company['id'], 'value': 0, 'source': 'registry', 'status': 'approved'})[0], 200)
        for classification in ('A', 'B', 'C', None):
            self.assertEqual(request('POST', '/api/whitespot', {'station_id': 'a', 'classification': classification})[0], 200)
            self.assertEqual(next(s for s in request('GET', '/api/stations')[1] if s['id'] == 'a')['whitespot_classification'], classification)
        self.assertEqual(request('POST', '/api/whitespot', {'station_id': 'a', 'classification': 'D'})[0], 400)
        self.assertEqual(request('POST', '/api/whitespot', {'station_id': 'missing', 'classification': 'A'})[0], 404)
        self.assertEqual(request('POST', '/api/whitespot', {'station_id': 'a', 'classification': 'B'})[0], 200)
        link = {'station_id': 'a', 'company_id': company['id'], 'evidence_note': 'Reviewed registry'}
        self.assertEqual(request('POST', '/api/station-company-links', link)[0], 400)
        link['reviewed'] = True
        self.assertEqual(request('POST', '/api/station-company-links', {**link, 'evidence_note': ''})[0], 400)
        self.assertEqual(request('POST', '/api/station-company-links', {**link, 'company_id': 'missing'})[0], 404)
        self.assertEqual(request('POST', '/api/station-company-links', {**link, 'station_id': 'missing'})[0], 404)
        self.assertEqual(request('POST', '/api/station-company-links', link)[0], 200)
        self.assertEqual(request('POST', '/api/station-company-links', {**link, 'station_id': 'b', 'evidence_source': 'registry', 'evidence_note': ''})[0], 200)
        self.assertEqual(request('POST', '/api/station-company-links', {**link, 'evidence_note': 'Updated'})[0], 200)
        server.initialize()
        stations = request('GET', '/api/companies')[1][0]['stations']
        self.assertEqual([s['id'] for s in stations], ['a', 'b'])
        self.assertEqual(stations[0]['evidence_note'], 'Updated')
        self.assertEqual(stations[1]['evidence_source'], 'registry')
        company_data = request('GET', '/api/companies')[1][0]
        self.assertEqual(company_data['linked_station_count'], 2)
        self.assertEqual(company_data['employee_count']['value'], 0)
        self.assertEqual(company_data['employee_count']['status'], 'approved')
        self.assertEqual(next(s for s in request('GET', '/api/stations')[1] if s['id'] == 'a')['whitespot_classification'], 'B')
        self.assertEqual(request('POST', '/api/station-company-links/unlink', link)[0], 200)
        self.assertEqual(request('GET', '/api/companies')[1][0]['linked_station_count'], 1)
        self.assertEqual(len(request('GET', '/api/stations')[1]), 19)

    def test_discovery_provenance_and_station_edit(self):
        httpd = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        conn = http.client.HTTPConnection('127.0.0.1', httpd.server_port)
        self.addCleanup(conn.close)
        headers = {'Host': f'127.0.0.1:{server.PORT}', 'Content-Type': 'application/json'}
        def request(method, path, body=None):
            conn.request(method, path, json.dumps(body) if body is not None else None, headers)
            response = conn.getresponse()
            return response.status, json.loads(response.read())
        candidate = {'name': 'Station', 'address': 'Old', 'organization': 'Unknown', 'source': '', 'lat': 49, 'lng': 12, 'provider_id': 'place-1', 'query_organization': 'KÜS', 'website': 'https://example.com'}
        with patch('urllib.request.urlopen', side_effect=AssertionError('network forbidden')):
            status, result = request('POST', '/api/discovery/add', candidate)
            self.assertEqual(status, 201)
            station_id = result['id']
            self.assertEqual(request('POST', '/api/discovery/add', candidate)[0], 409)
            self.assertEqual(request('POST', '/api/stations/edit', {'station_id': station_id, 'name': 'Renamed', 'address': 'New', 'review_status': 'approved'})[0], 200)
            self.assertEqual(request('POST', '/api/stations/edit', {'station_id': station_id, 'source': 'forged'})[0], 400)
            self.assertEqual(request('POST', '/api/stations/edit', {'station_id': station_id, 'review_status': 'invalid'})[0], 400)
            self.assertEqual(request('POST', '/api/stations/edit', {'station_id': 'missing', 'name': 'X'})[0], 404)
            server.initialize()
            station = next(s for s in request('GET', '/api/stations')[1] if s['id'] == station_id)
            self.assertEqual(station['discovery_provenance']['provider_id'], 'place-1')
            self.assertEqual(station['discovery_provenance']['query_organization'], 'KÜS')
            self.assertEqual(station['discovery_provenance']['website'], 'https://example.com')
            self.assertEqual(station['discovery_provenance']['verification'], 'unverified')
            self.assertTrue(station['discovery_provenance']['saved_at'])
            self.assertEqual(station['review_status'], 'needs review')
            self.assertEqual(station['org'], 'Unknown')
            self.assertIsNone(station['coordinates'])
            self.assertEqual(station['edit_history'][0]['changes']['address'], {'old': 'Old', 'new': 'New'})
            self.assertEqual(station['edit_history'][0]['changes']['coordinates']['old'], {'lat': 49, 'lng': 12})
            self.assertTrue(all(c['status'] == 'needs review' for c in station['claims']))

    def test_offline_review_unlink_and_geocode_controls(self):
        httpd = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        conn = http.client.HTTPConnection('127.0.0.1', httpd.server_port)
        self.addCleanup(conn.close)
        headers = {'Host': f'127.0.0.1:{server.PORT}', 'Content-Type': 'application/json'}
        def request(method, path, body=None):
            conn.request(method, path, json.dumps(body) if body is not None else None, headers)
            response = conn.getresponse()
            return response.status, json.loads(response.read())
        with patch('urllib.request.urlopen', side_effect=AssertionError('network forbidden')):
            _, candidate = request('POST', '/api/discovery/add', {'name': 'Candidate', 'address': 'Old'})
            station_id = candidate['id']
            for decision in ('approved', 'rejected'):
                self.assertEqual(request('POST', '/api/candidates/review', {'station_id': station_id, 'decision': decision})[0], 200)
            self.assertEqual(request('POST', '/api/candidates/review', {'station_id': 'missing', 'decision': 'approved'})[0], 404)
            self.assertEqual(request('POST', '/api/candidates/review', {'station_id': 'real1', 'decision': 'approved'})[0], 400)
            self.assertEqual(request('POST', '/api/candidates/review', {'station_id': station_id, 'decision': 'invalid'})[0], 400)
            _, company = request('POST', '/api/companies', {'name': 'Company'})
            link = {'station_id': station_id, 'company_id': company['id'], 'evidence_note': 'Evidence', 'reviewed': True}
            self.assertEqual(request('POST', '/api/station-company-links', link)[0], 200)
            self.assertEqual(request('POST', '/api/station-company-links/unlink', link)[0], 200)
            self.assertEqual(request('POST', '/api/station-company-links/unlink', link)[0], 404)
            self.assertEqual(request('GET', '/api/companies')[1][0]['stations'], [])
            query = '?station_id=' + station_id + '&company_id=' + company['id']
            history = request('GET', '/api/station-company-links/history' + query)[1]['history']
            self.assertEqual([h['action'] for h in history], ['linked', 'unlinked'])
            self.assertEqual(history[-1]['evidence_note'], 'Evidence')
            payload = {'station_id': station_id, 'lat': 49, 'lng': 12, 'provider': 'Google', 'address': 'Result address'}
            self.assertEqual(request('POST', '/api/geocode/save', payload)[0], 200)
            for field, value in [('lat', True), ('lng', 181), ('lat', float('nan')), ('provider', '')]:
                self.assertEqual(request('POST', '/api/geocode/save', {**payload, field: value})[0], 400)
            self.assertEqual(request('POST', '/api/geocode/save', {**payload, 'station_id': 'missing'})[0], 404)
            server.initialize()
            station = next(s for s in request('GET', '/api/stations')[1] if s['id'] == station_id)
            self.assertEqual(station['review_status'], 'rejected')
            self.assertEqual(station['coordinates'], {'lat': 49, 'lng': 12})
            self.assertEqual(station['geocode_provenance']['address'], 'Result address')
            self.assertEqual(request('POST', '/api/stations/edit', {'station_id': station_id, 'address': 'New'})[0], 200)
            station = next(s for s in request('GET', '/api/stations')[1] if s['id'] == station_id)
            self.assertIsNone(station['coordinates'])
            self.assertIsNone(station['geocode_provenance'])
            self.assertEqual(len(request('GET', '/api/station-company-links/history' + query)[1]['history']), 2)

    def test_persisted_batch_endpoints_and_csv(self):
        server.import_csv('stations', 'id,name,org,address,lat,lng\na,Station,Org,Address,49,12\n')
        server.import_csv('businesses', 'id,name,category,address,lat,lng\n=evil,Business,Workshop,Address,49.1,12.1\nc,Other,Shop,Address,49.2,12.2\n')
        httpd = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        conn = http.client.HTTPConnection('127.0.0.1', httpd.server_port)
        self.addCleanup(conn.close)
        headers = {'Host': f'127.0.0.1:{server.PORT}', 'Content-Type': 'application/json'}
        with patch.object(server, 'post_provider', side_effect=AssertionError('network forbidden')):
            conn.request('POST', '/api/routes/batch', json.dumps({'station_id': 'a', 'business_ids': ['=evil', 'c'], 'mode': 'mock'}), headers)
            response = conn.getresponse()
            self.assertEqual(response.status, 200)
            batch = json.loads(response.read())
            with patch.object(server, 'google_route', side_effect=[{'provider': 'Google Routes', 'seconds': 5, 'distance_meters': 10}, ValueError('failed')]):
                live = server.batch_routes('a', ['=evil', 'c'], 'google')
            server.initialize()
            for expected in (batch, live):
                conn.request('GET', '/api/routes/batch/' + expected['batch_id'], headers=headers)
                response = conn.getresponse()
                self.assertEqual(response.status, 200)
                self.assertEqual(json.loads(response.read()), expected)
            conn.request('GET', '/api/routes/batch/' + live['batch_id'] + '/export.csv', headers=headers)
            response = conn.getresponse()
            self.assertEqual(response.status, 200)
            self.assertTrue(response.getheader('Content-Type').startswith('text/csv'))
            rows = list(csv.DictReader(io.StringIO(response.read().decode('utf-8-sig'))))
            self.assertEqual(rows[0]['Mode'], 'google')
            self.assertEqual(rows[0]['Business ID'], "'=evil")
            self.assertEqual(rows[0]['Provider'], 'Google Routes')
            self.assertTrue(rows[1]['Error'])
            conn.request('GET', '/api/routes/batch/' + batch['batch_id'] + '/export.csv', headers=headers)
            response = conn.getresponse()
            rows = list(csv.DictReader(io.StringIO(response.read().decode('utf-8-sig'))))
            self.assertEqual(rows[0]['Mode'], 'mock')
            self.assertEqual(rows[0]['Provider'], 'Mock offline estimate')
            conn.request('GET', '/api/routes/batch/' + '0' * 32, headers=headers)
            response = conn.getresponse()
            self.assertEqual(response.status, 404)
            response.read()

if __name__ == '__main__': unittest.main()
