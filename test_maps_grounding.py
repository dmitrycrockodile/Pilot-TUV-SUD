import copy
import json
import unittest
from unittest.mock import patch, MagicMock

import maps_grounding as mg


class MapsGroundingTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict('os.environ', {'GEMINI_API_KEY': 'secret', 'GEMINI_MAPS_MODEL': 'gemini-test'}, clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)
        self.connection = MagicMock()
        self.factory = patch('maps_grounding.http.client.HTTPSConnection', return_value=self.connection)
        self.factory_mock = self.factory.start()
        self.addCleanup(self.factory.stop)
        self.data = {'candidates': [{'finishReason': 'STOP', 'content': {'parts': [{'text': 'Answer'}]},
                     'groundingMetadata': {'groundingChunks': [
                         {'maps': {'title': 'A', 'uri': 'https://maps.google.com/?cid=42', 'placeId': 'places/abc'}},
                         {'maps': {'title': 'B', 'uri': 'https://www.google.com/maps/place/B', 'placeId': 'def'}}],
                         'groundingSupports': [{'segment': {'text': 'Answer', 'startIndex': 0, 'endIndex': 6}, 'groundingChunkIndices': [0, 1]}]}}]}
        self.connection.getresponse.return_value.status = 200

    def send(self, data=None, **kwargs):
        self.connection.getresponse.return_value.read.return_value = json.dumps(data if data is not None else self.data).encode()
        return mg.ground_maps('Find a place', 'abc', **kwargs)

    def test_request_and_preservation(self):
        result = self.send(latitude=1.5, longitude=-2)
        self.assertEqual(result['location_match'], 'matched')
        self.assertEqual(result['attribution_status'], 'unverified')
        self.assertEqual(result['grounding_chunks'], self.data['candidates'][0]['groundingMetadata']['groundingChunks'])
        self.assertEqual(result['grounding_supports'], self.data['candidates'][0]['groundingMetadata']['groundingSupports'])
        args, kwargs = self.connection.request.call_args
        self.assertEqual(args, ('POST', '/v1beta/models/gemini-test:generateContent'))
        body = json.loads(kwargs['body'])
        self.assertEqual(body['tools'], [{'googleMaps': {}}])
        self.assertEqual(body['toolConfig']['retrievalConfig']['latLng'], {'latitude': 1.5, 'longitude': -2})
        self.assertNotIn('secret', args[1])
        self.connection.close.assert_called_once()

    def test_unresolved(self):
        self.connection.getresponse.return_value.read.return_value = json.dumps(self.data).encode()
        self.assertEqual(mg.ground_maps('query', 'other')['location_match'], 'unresolved')
        self.assertEqual(mg.ground_maps('query', None)['location_match'], 'unresolved')

    def test_rejects_unsafe_and_missing_attribution(self):
        for uri in ['http://maps.google.com/x', 'https://maps.google.com.evil.test/', 'https://maps.google.com@evil.test/', 'https://www.google.com/notmaps', 'https://maps.google.com:444/x', 'javascript:alert(1)']:
            with self.subTest(uri=uri):
                data = copy.deepcopy(self.data)
                data['candidates'][0]['groundingMetadata']['groundingChunks'][0]['maps']['uri'] = uri
                with self.assertRaises(mg.MapsGroundingError):
                    self.send(data)
        data = copy.deepcopy(self.data)
        data['candidates'][0]['groundingMetadata']['groundingChunks'] = []
        with self.assertRaises(mg.MapsGroundingError):
            self.send(data)

    def test_review_attribution_fails_closed_and_missing_support_is_ungrounded(self):
        for field in ('reviewSnippets', 'authorAttribution'):
            data = copy.deepcopy(self.data)
            data['candidates'][0]['groundingMetadata']['groundingChunks'][0]['maps'][field] = {'name': 'author'}
            with self.assertRaises(mg.MapsGroundingError):
                self.send(data)
        data = copy.deepcopy(self.data)
        del data['candidates'][0]['groundingMetadata']['groundingSupports']
        self.assertEqual(self.send(data)['attribution_status'], 'ungrounded')

    def test_rejects_truncation_and_bad_support(self):
        for change in ('finish', 'support'):
            data = copy.deepcopy(self.data)
            if change == 'finish':
                data['candidates'][0]['finishReason'] = 'MAX_TOKENS'
            else:
                data['candidates'][0]['groundingMetadata']['groundingSupports'][0]['groundingChunkIndices'] = [99]
            with self.assertRaises(mg.MapsGroundingError):
                self.send(data)

    def test_configuration_and_bounds(self):
        for model in ('', '../bad', 'model:generateContent', 'a/b'):
            with patch.dict('os.environ', {'GEMINI_MAPS_MODEL': model}):
                with self.assertRaises(mg.MapsGroundingError):
                    mg.ground_maps('query', None)
        for lat, lon in [(91, 0), (float('nan'), 0), (True, 1), (1, None)]:
            with self.assertRaises(mg.MapsGroundingError):
                mg.ground_maps('query', None, lat, lon)
        self.factory_mock.assert_not_called()

    def test_provider_errors_are_sanitized(self):
        self.connection.getresponse.return_value.status = 400
        with self.assertRaises(mg.MapsGroundingError) as error:
            self.send()
        self.assertNotIn('secret', str(error.exception))
        self.connection.request.side_effect = OSError('secret')
        with self.assertRaises(mg.MapsGroundingError) as error:
            self.send()
        self.assertNotIn('secret', str(error.exception))

    def test_oversized_and_invalid_json(self):
        for raw in (b'x' * (mg._MAX_RESPONSE + 1), b'{'):
            self.connection.getresponse.return_value.read.return_value = raw
            with self.assertRaises(mg.MapsGroundingError):
                mg.ground_maps('query', None)


if __name__ == '__main__':
    unittest.main()
