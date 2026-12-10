import unittest

from candidate_research_extraction import extract_candidate_research, validate_candidate_research


class CandidateResearchTests(unittest.TestCase):
    def setUp(self):
        self.sources = [
            {'id': 'a', 'text': 'Acme operates this station. 3 lanes. At least 12 employees. Alice Smith; Bob Jones.', 'scope': 'station', 'date': '2024-01-01'},
            {'id': 'b', 'text': 'Acme has 8 locations. PTI inspections are offered.', 'scope': 'company', 'date': '2023'},
        ]

    def test_multisource_and_metadata(self):
        raw = {'operator': [{'source_id': 'a', 'quote': 'Acme operates this station.', 'value': 'Acme'}],
               'company_locations': [{'source_id': 'b', 'quote': 'Acme has 8 locations.', 'value': 8, 'kind': 'exact'}],
               'company_employees': [{'source_id': 'a', 'quote': 'At least 12 employees.', 'value': 12, 'kind': 'minimum'}],
               'station_lanes': [{'source_id': 'a', 'quote': '3 lanes.', 'value': 3, 'kind': 'exact'}],
               'PTI': [{'source_id': 'b', 'quote': 'PTI inspections are offered.', 'value': 'Yes'}]}
        calls = []
        result = extract_candidate_research(self.sources, lambda prompt: calls.append(prompt) or raw)
        self.assertEqual(len(calls), 1)
        self.assertEqual(result['company_locations'][0]['source_scope'], 'company')
        self.assertEqual(result['company_locations'][0]['scope'], 'unknown')
        self.assertEqual(result['company_locations'][0]['observed_date'], '2023')
        self.assertEqual(result['company_employees'][0]['kind'], 'minimum')
        self.assertEqual(result['network'][0]['value'], 'Unknown')

    def test_bad_evidence_and_count_qualifiers_fail_closed(self):
        source = [{'id': 'a', 'text': 'About 3 lanes; 2-4 employees; at least 12 locations.', 'scope': 'company'}]
        raw = {'station_lanes': [{'source_id': 'a', 'quote': 'About 3 lanes', 'value': 3, 'kind': 'exact'}],
               'company_employees': [{'source_id': 'a', 'quote': '2-4 employees', 'value': 2, 'kind': 'exact'}],
               'company_locations': [{'source_id': 'a', 'quote': 'at least 12 locations', 'value': 12, 'kind': 'exact'}],
               'operator': [{'source_id': 'a', 'quote': 'fake', 'value': 'fake'}]}
        result = validate_candidate_research(raw, source)
        for field in raw:
            self.assertEqual(result[field][0]['value'], 'Unknown')

    def test_people_require_independent_validation_and_are_deduplicated(self):
        raw = {'listed_people': [{'source_id': 'a', 'name': n, 'quote': n} for n in
                                 ['Alice Smith', 'Alice Smith', 'Bob Jones', 'Invented Person']]}
        self.assertEqual(validate_candidate_research(raw, self.sources)['company_employees'][0]['value'], 'Unknown')
        result = validate_candidate_research(raw, self.sources, person_validator=lambda name, quote, source: name == 'Alice Smith')
        self.assertEqual(result['company_employees'][0]['value'], 'Unknown')

    def test_fragments_negations_and_unrelated_numbers_rejected(self):
        source = [{'id': 'x', 'scope': 'company', 'text': 'We do not offer PTI inspections. In 2024 we had 3 employees and 8 partners. We provide damage reports.'}]
        raw = {'PTI': [{'source_id': 'x', 'quote': 'offer PTI inspections', 'value': 'Yes'}],
               'company_locations': [{'source_id': 'x', 'quote': 'In 2024 we had 3 employees and 8 partners.', 'value': 8, 'kind': 'exact'}],
               'GGA': [{'source_id': 'x', 'quote': 'We provide damage reports.', 'value': 'Yes'}]}
        result = validate_candidate_research(raw, source)
        for field in raw:
            self.assertEqual(result[field][0]['value'], 'Unknown')

    def test_bad_json_and_duplicate_sources(self):
        self.assertEqual(validate_candidate_research('not json', self.sources)['PTI'][0]['value'], 'Unknown')
        with self.assertRaises(ValueError):
            extract_candidate_research(self.sources + [self.sources[0]], lambda _: {})


if __name__ == '__main__':
    unittest.main()
