import io
import json
import unittest
from unittest.mock import patch
import discovery

class Response:
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def read(self, size): return json.dumps({'places':[{'id':'p1','displayName':{'text':'Test'},'formattedAddress':'Address','location':{'latitude':49,'longitude':12}}]}).encode()

class DiscoveryTests(unittest.TestCase):
    def test_no_credentials_no_call(self):
        with patch.dict('os.environ', {}, clear=True), patch('urllib.request.urlopen') as call:
            with self.assertRaises(RuntimeError): discovery.search_candidates('GTÜ', 'Regensburg')
            call.assert_not_called()
    def test_candidate_unverified(self):
        with patch.dict('os.environ', {'GOOGLE_MAPS_API_KEY':'test'}), patch('urllib.request.urlopen', return_value=Response()):
            result = discovery.search_candidates('GTÜ', 'Regensburg')
            self.assertEqual(result[0]['verification'], 'unverified')
            self.assertEqual(result[0]['query_organization'], 'GTÜ')
    def test_bad_input(self):
        with self.assertRaises(ValueError): discovery.search_candidates('anything', 'Regensburg')

    def test_geography_and_request_bias(self):
        places = [
            {'id': 'center', 'location': {'latitude': 49.0195, 'longitude': 12.0974}},
            {'id': 'far', 'location': {'latitude': 50, 'longitude': 12}},
            {'id': 'missing'},
            {'id': 'invalid', 'location': {'latitude': 91, 'longitude': 12}},
        ]
        response = Response()
        response.read = lambda size: json.dumps({'places': places}).encode()
        with patch.dict('os.environ', {'GOOGLE_MAPS_API_KEY': 'test'}), patch('urllib.request.urlopen', return_value=response) as call:
            candidates = discovery.search_candidates('GTÜ', 'Regensburg')
        self.assertEqual([c['geographic_status'] for c in candidates], ['inside', 'outside', 'unknown', 'unknown'])
        self.assertEqual(candidates[0]['distance_km'], 0)
        self.assertGreater(candidates[1]['distance_km'], 30)
        self.assertIsNone(candidates[2]['distance_km'])
        self.assertEqual(discovery.geographic_counts(candidates), {'inside': 1, 'outside': 1, 'unknown': 2})
        bias = json.loads(call.call_args.args[0].data)['locationBias']['circle']
        self.assertEqual(bias['center'], {'latitude': 49.0195, 'longitude': 12.0974})
        self.assertEqual(bias['radius'], 30000)

    def test_custom_center_and_radius(self):
        with patch.dict('os.environ', {'GOOGLE_MAPS_API_KEY': 'test'}), patch('urllib.request.urlopen', return_value=Response()) as call:
            result = discovery.search_candidates('GTÜ', 'Regensburg', center_lat=49, center_lng=12, radius_km=100)
        self.assertEqual(result[0]['geographic_status'], 'inside')
        self.assertEqual(result[0]['distance_km'], 0)
        self.assertEqual(json.loads(call.call_args.args[0].data)['locationBias']['circle']['radius'], 50000)

    def test_invalid_geographic_parameters_do_not_call(self):
        for kwargs in ({'center_lat': 91}, {'center_lng': -181}, {'radius_km': 0},
                       {'radius_km': -1}, {'center_lat': float('nan')},
                       {'radius_km': float('inf')}, {'center_lng': True}, {'center_lat': '49'}):
            with self.subTest(kwargs=kwargs), patch('urllib.request.urlopen') as call:
                with self.assertRaises(ValueError):
                    discovery.search_candidates('GTÜ', 'Regensburg', **kwargs)
                call.assert_not_called()

if __name__ == '__main__': unittest.main()
