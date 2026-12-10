import csv
import io
import unittest

from import_mapping import preview_mapping


class MappingTests(unittest.TestCase):
    columns = {'id': 'Nr', 'name': 'Firma', 'address': 'Ort', 'lat': 'Breite', 'lng': 'Länge'}

    def test_unicode_quoted_values_and_constants(self):
        result = preview_mapping('stations', 'Nr,Firma,Ort,Breite,Länge\n1,"Müller, 東京",Köln,50.9,6.9\n', self.columns, {'org': ' TÜV '})
        self.assertEqual(result['errors'], [])
        rows = list(csv.DictReader(io.StringIO(result['csv'])))
        self.assertEqual(rows, [{'id': '1', 'name': 'Müller, 東京', 'org': 'TÜV', 'address': 'Köln', 'lat': '50.9', 'lng': '6.9'}])
        self.assertEqual(result['headers'], ['Nr', 'Firma', 'Ort', 'Breite', 'Länge'])

    def test_businesses_and_missing_coordinates(self):
        cols = dict(self.columns, category='Firma')
        result = preview_mapping('businesses', 'Nr,Firma,Ort,Breite,Länge\n1,A,B,,\n', cols)
        self.assertIsNone(result['csv'])
        self.assertEqual({e['field'] for e in result['errors']}, {'lat', 'lng'})
        self.assertEqual(result['rows'][0]['lat'], '')

    def test_invalid_and_duplicate_records(self):
        text = 'Nr,Firma,Ort,Breite,Länge\n1,A,B,nan,181\n1,A,B,91,-181\n'
        result = preview_mapping('stations', text, self.columns, {'org': 'x'})
        self.assertEqual(len(result['errors']), 5)
        self.assertIsNone(result['csv'])

    def test_configuration_and_source_errors(self):
        text = 'Nr,Firma,Ort,Breite,Länge\n1,A,B,0,0\n'
        for columns, constants in [(self.columns, {}), (self.columns, {'org': 'x', 'id': 'y'}), (dict(self.columns, name='absent'), {'org': 'x'})]:
            with self.subTest(columns=columns, constants=constants), self.assertRaises(ValueError):
                preview_mapping('stations', text, columns, constants)
        with self.assertRaises(ValueError):
            preview_mapping('stations', 'Nr,Nr\n1,2', self.columns, {'org': 'x'})
        with self.assertRaises(ValueError):
            preview_mapping('stations', text + '2,"unterminated', self.columns, {'org': 'x'})

    def test_bad_row_shape_empty_and_long(self):
        header = 'Nr,Firma,Ort,Breite,Länge\n'
        for text in (header, header + '1,A,B,0\n', header + '1,A,B,0,0,extra\n', header + '1,' + 'x' * 501 + ',B,0,0\n'):
            with self.subTest(text=text):
                result = preview_mapping('stations', text, self.columns, {'org': 'x'})
                self.assertTrue(result['errors'])
                self.assertIsNone(result['csv'])


if __name__ == '__main__':
    unittest.main()
