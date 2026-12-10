import json
import unittest
import server

class ClassificationTests(unittest.TestCase):
    def test_generic_accident_assessment_is_unknown(self):
        text = 'Gutachter prüfen das Ausmaß und die Ursache Ihres Unfalls.'
        data = {f:{'value':'Unknown','evidence':''} for f in server.KEYS}
        data['GGA'] = {'value':'Yes','evidence':text}
        result = server.validate_extraction(json.dumps(data), text)[2]
        self.assertEqual(result['value'], 'Unknown')
        self.assertTrue(result['warning'])
    def test_explicit_reconstruction_still_needs_review(self):
        text = 'Wir bieten Unfallrekonstruktion an.'
        data = {f:{'value':'Unknown','evidence':''} for f in server.KEYS}
        data['GGA'] = {'value':'Yes','evidence':text}
        self.assertEqual(server.validate_extraction(json.dumps(data), text)[2]['value'], 'Yes')
    def test_unfallanalytisch_requires_service_context(self):
        self.assertEqual(server.gga_review_gate('Yes', 'Unfallanalytische Gutachten')[0], 'Unknown')
        self.assertEqual(server.gga_review_gate('Yes', 'Wir erstellen unfallanalytische Gutachten.')[0], 'Yes')
    def test_sga_missed_evidence_is_flagged_not_asserted(self):
        text = 'Unsere Leistungen: Unfallgutachten Um Reparaturkosten und Wertminderung zu beurteilen.'
        data = {f:{'value':'Unknown','evidence':''} for f in server.KEYS}
        result = server.validate_extraction(json.dumps(data), text)[1]
        self.assertEqual(result['value'], 'Unknown')
        self.assertIn('Unfallgutachten', result['evidence'])
        self.assertTrue(result['warning'])
    def test_court_expert_language(self):
        positive = 'Als Sachverständige erstellen wir im Auftrag von Amts- und Landgerichten Gutachten zur Kraftfahrzeugtechnik.'
        self.assertEqual(server.gga_review_gate('Yes', positive)[0], 'Yes')
        self.assertEqual(server.gga_review_gate('Yes', 'Wir arbeiten gegenüber dem Landgericht.')[0], 'Unknown')
        self.assertEqual(server.gga_review_gate('Yes', 'Wir erstellen keine Gerichtsgutachten.')[0], 'Unknown')
    def test_first_person_court_assignments(self):
        self.assertEqual(server.gga_review_gate('Yes', 'Ich bin regelmäßig im Rahmen gerichtlicher Beauftragungen tätig.')[0], 'Yes')
        self.assertEqual(server.gga_review_gate('Yes', 'Ich biete keine Gerichtsgutachten an.')[0], 'Unknown')
        self.assertEqual(server.gga_review_gate('Yes', 'Gerichtliche Beauftragungen')[0], 'Unknown')
    def test_negative_phrase_not_accepted_as_yes(self):
        self.assertEqual(server.gga_review_gate('Yes', 'Wir bieten keine Unfallrekonstruktion.')[0], 'Unknown')

if __name__ == '__main__': unittest.main()
