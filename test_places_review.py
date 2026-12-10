import io
import json
import os
import unittest
from unittest.mock import patch
import places_review


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.candidate = {'provider_id': 'ChIJ_abc-123', 'name': 'Candidate name', 'address': 'Candidate address'}
        self.details = {'id': 'ChIJ_abc-123', 'displayName': {'text': 'Example'}, 'formattedAddress': 'Street', 'websiteUri': 'https://example.org'}
        self.output = {k: {'status': 'unknown', 'value': None, 'evidence': None} for k in places_review.PLACE_FIELDS}
        self.output['name'] = {'status': 'found', 'value': 'Example', 'evidence': 'Example'}
        self.provider = lambda _: ('test-model', lambda prompt: json.dumps(self.output))
        discovery = patch('places_review.research_source_discovery.discover', side_effect=ValueError('unavailable'))
        self.discovery = discovery.start()
        self.addCleanup(discovery.stop)

    def test_gates_and_id_validation(self):
        with patch('urllib.request.urlopen') as network:
            with self.assertRaises(ValueError):
                places_review.review(self.candidate, False, self.provider)
            for identifier in ('https://evil.test/x', '../abc', 'abc?key=x', 'places/abc', ''):
                with self.assertRaises(ValueError):
                    places_review.review({**self.candidate, 'provider_id': identifier}, True, self.provider)
            network.assert_not_called()

    def test_profile_and_mask(self):
        prompts = []
        provider = lambda _: ('test-model', lambda prompt: prompts.append(prompt) or json.dumps(self.output))
        with patch.dict(os.environ, {'GOOGLE_MAPS_API_KEY': 'test'}), patch('urllib.request.urlopen', return_value=io.BytesIO(json.dumps(self.details).encode())) as network:
            result = places_review.review(self.candidate, True, provider)
        request = network.call_args.args[0]
        self.assertEqual(request.full_url, 'https://places.googleapis.com/v1/places/ChIJ_abc-123')
        self.assertNotIn('photos', request.get_header('X-goog-fieldmask'))
        self.assertNotIn('reviews', request.get_header('X-goog-fieldmask'))
        self.assertNotIn('Candidate name', prompts[0])
        fields = {item['field']: item for item in result['profile']}
        self.assertEqual(fields['name']['value'], 'Example')
        self.assertEqual(fields['name']['source']['field'], 'displayName.text')
        self.assertEqual(fields['operator']['status'], 'unknown')
        self.assertEqual(fields['pti']['status'], 'unknown')
        self.assertEqual(result['model'], 'test-model')
        self.assertIn('not been cleared', result['warning'])
        network.assert_called_once()

    def test_website_proposals_are_separate_and_unverified(self):
        self.discovery.side_effect = None
        self.discovery.return_value = [
            {'url': 'https://example.org/', 'text': 'Operator Example Ltd offers vehicle inspections.', 'observed_date': '2026-01-01'},
            {'url': 'https://example.org/team', 'text': 'Example Ltd has 5 employees.', 'observed_date': '2026-01-02'}]
        calls = []
        def call(prompt):
            calls.append(prompt)
            if len(calls) == 1:
                return json.dumps(self.output)
            sources = json.loads(prompt.split('DATA: ', 1)[1])
            self.assertEqual([s['scope'] for s in sources], ['unknown', 'unknown'])
            return {'operator': [{'source_id': sources[0]['id'], 'value': 'Example Ltd', 'quote': 'Operator Example Ltd offers vehicle inspections.'}],
                    'PTI': [{'source_id': sources[0]['id'], 'value': 'Yes', 'quote': 'Operator Example Ltd offers vehicle inspections.'}],
                    'company_employees': [{'source_id': sources[1]['id'], 'value': 5, 'kind': 'exact', 'quote': 'Example Ltd has 5 employees.'}]}
        with patch.dict(os.environ, {'GOOGLE_MAPS_API_KEY': 'test'}), patch('urllib.request.urlopen', return_value=io.BytesIO(json.dumps(self.details).encode())):
            result = places_review.review({**self.candidate, 'website': 'https://attacker.test'}, True, lambda _: ('model', call))
        self.discovery.assert_called_once_with('https://example.org', limit=5)
        self.assertEqual(len(calls), 2)
        self.assertEqual(result['enrichment']['status'], 'completed')
        self.assertEqual([x['field'] for x in result['enrichment']['findings']], ['operator', 'PTI', 'company_employees'])
        self.assertEqual(result['enrichment']['findings'][0]['observed_date'], '2026-01-01')
        self.assertEqual(result['enrichment']['findings'][0]['scope'], 'unknown')
        self.assertEqual(len(result['enrichment']['sources']), 2)
        self.assertIn('unverified', result['enrichment']['warning'])
        self.assertEqual(next(x for x in result['profile'] if x['field'] == 'operator')['status'], 'unknown')

    def test_large_source_and_failure_preserve_profile(self):
        self.discovery.side_effect = None
        self.discovery.return_value = [{'url': 'https://example.org/', 'text': 'x' * 30001, 'observed_date': '2026-01-01'}]
        with patch.dict(os.environ, {'GOOGLE_MAPS_API_KEY': 'test'}), patch('urllib.request.urlopen', return_value=io.BytesIO(json.dumps(self.details).encode())):
            result = places_review.review(self.candidate, True, self.provider)
        self.assertEqual(result['enrichment']['status'], 'unavailable')
        self.assertEqual(result['profile'][0]['value'], 'Example')

    def test_extractor_failure_keeps_sources_and_profile(self):
        self.discovery.side_effect = None
        self.discovery.return_value = [{'url': 'https://example.org/', 'text': 'Some text', 'observed_date': '2026-01-01'}]
        with patch('places_review.candidate_research_extraction.extract_candidate_research', side_effect=ValueError()), patch.dict(os.environ, {'GOOGLE_MAPS_API_KEY': 'test'}), patch('urllib.request.urlopen', return_value=io.BytesIO(json.dumps(self.details).encode())):
            result = places_review.review(self.candidate, True, self.provider)
        self.assertEqual(result['enrichment']['status'], 'unavailable')
        self.assertEqual(len(result['enrichment']['sources']), 1)
        self.assertEqual(result['profile'][0]['value'], 'Example')

    def test_website_failure_reasons_are_safe_and_preserve_profile(self):
        page = {'url': 'https://example.org/', 'text': 'Some text', 'observed_date': '2026-01-01'}
        cases = [
            ('no_site', None, None, 'No website'),
            ('robots_unavailable', 'error', None, 'robots.txt'),
            ('robots_disallowed_or_no_pages', [], None, 'disallow'),
            ('source_too_long', [{**page, 'text': 'x' * 30001}], None, 'size limit'),
            ('gateway', [page], RuntimeError('secret-token https://private.example/?token=secret-token'), 'gateway'),
        ]
        for name, discovery_result, extraction_error, expected in cases:
            with self.subTest(name=name):
                self.details['websiteUri'] = None if name == 'no_site' else 'https://example.org'
                self.discovery.reset_mock()
                self.discovery.side_effect = (RuntimeError('secret-token https://private.example/?token=secret-token')
                                              if discovery_result == 'error' else None)
                self.discovery.return_value = discovery_result
                with patch('places_review.candidate_research_extraction.extract_candidate_research', side_effect=extraction_error), patch.dict(os.environ, {'GOOGLE_MAPS_API_KEY': 'test'}), patch('urllib.request.urlopen', return_value=io.BytesIO(json.dumps(self.details).encode())):
                    result = places_review.review(self.candidate, True, self.provider)
                enrichment = result['enrichment']
                self.assertEqual(enrichment['status'], 'unavailable')
                self.assertIn(expected, enrichment['reason'])
                self.assertNotIn('secret-token', enrichment['reason'])
                self.assertNotIn('https://', enrichment['reason'])
                self.assertEqual(result['profile'][0]['value'], 'Example')
                if name == 'no_site':
                    self.discovery.assert_not_called()

    def test_reject_fabricated_evidence_and_id(self):
        with patch.dict(os.environ, {'GOOGLE_MAPS_API_KEY': 'test'}), patch('urllib.request.urlopen', side_effect=lambda *a, **k: io.BytesIO(json.dumps(self.details).encode())):
            self.output['website'] = {'status': 'found', 'value': 'https://evil.test', 'evidence': 'https://example.org'}
            result = places_review.review(self.candidate, True, self.provider)
            fields = {item['field']: item for item in result['profile']}
            self.assertEqual(fields['website']['status'], 'unknown')
            self.assertIsNone(fields['website']['evidence'])
            self.assertEqual(fields['name']['status'], 'found')
            self.details['id'] = 'different'
            with self.assertRaises(ValueError):
                places_review.review(self.candidate, True, self.provider)


if __name__ == '__main__':
    unittest.main()
