import unittest
from candidates import validate_candidate

class CandidateTests(unittest.TestCase):
    def test_valid(self):
        c = validate_candidate({'name':' Test ', 'address':'Address', 'lat':49, 'lng':12})
        self.assertEqual(c['name'], 'Test')
        self.assertEqual(c['coordinates']['lat'], 49)
    def test_bad_coordinates_and_source(self):
        for extra in ({'lat':float('nan'),'lng':12}, {'source':'javascript:alert(1)'}, {'lat':49}):
            with self.assertRaises(ValueError): validate_candidate({'name':'Test','address':'Address', **extra})

if __name__ == '__main__': unittest.main()
