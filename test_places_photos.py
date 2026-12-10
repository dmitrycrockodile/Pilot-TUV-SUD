import io
import json
import os
import unittest
from unittest.mock import patch

import places_photos
import server


class Response:
    def __init__(self, value):
        self.data = json.dumps(value).encode()
    def __enter__(self):
        return self
    def __exit__(self, *args):
        pass
    def read(self, limit):
        return self.data[:limit]


class PlacesPhotosTests(unittest.TestCase):
    @patch.dict(os.environ, {'GOOGLE_MAPS_API_KEY': 'secret'})
    def test_success_and_no_key_in_urls(self):
        responses = [Response({'photos': [{'name': 'places/abc/photos/photo_1', 'googleMapsUri': 'https://maps.google.com/place/1', 'authorAttributions': [{'displayName': 'Author', 'uri': 'https://maps.google.com/user/1'}]}]}), Response({'photoUri': 'https://lh3.googleusercontent.com/image'})]
        with patch.object(places_photos._opener, 'open', side_effect=responses) as call:
            result = places_photos.get_photos('abc')
        self.assertEqual(result['photos'][0]['attributions'][0]['display_name'], 'Author')
        self.assertEqual(result['photos'][0]['google_maps_uri'], 'https://maps.google.com/place/1')
        for args in call.call_args_list:
            request = args.args[0]
            self.assertNotIn('secret', request.full_url)
            self.assertEqual(request.get_header('X-goog-api-key'), 'secret')

    @patch.dict(os.environ, {'GOOGLE_MAPS_API_KEY': 'secret'})
    def test_rejects_bad_place_ids_before_network(self):
        with patch.object(places_photos._opener, 'open') as call:
            for value in ('../evil', 'abc?key=x', '', None, 'a' * 257):
                with self.assertRaises(ValueError):
                    places_photos.get_photos(value)
            call.assert_not_called()

    def test_image_url_validation(self):
        for url in ('http://lh3.googleusercontent.com/a', 'https://lh3.googleusercontent.com.evil.test/a', 'https://evil.test@lh3.googleusercontent.com/a', 'https://lh3.googleusercontent.com:444/a', 'https://lh3.googleusercontent.com/a?key=secret', 'https://127.0.0.1/a'):
            self.assertFalse(places_photos._image_url(url), url)
        self.assertTrue(places_photos._image_url('https://lh3.googleusercontent.com/a?x=1'))

    @patch.dict(os.environ, {'GOOGLE_MAPS_API_KEY': 'secret'})
    def test_missing_source_skips_and_invalid_media_fails(self):
        photo = {'name': 'places/abc/photos/xyz', 'googleMapsUri': 'https://www.google.com/maps/x'}
        with patch.object(places_photos._opener, 'open', side_effect=[Response({'photos': [{}]})]) as call:
            self.assertEqual(places_photos.get_photos('abc'), {'photos': []})
            self.assertEqual(call.call_count, 1)
        with patch.object(places_photos._opener, 'open', side_effect=[Response({'photos': [photo]}), Response({'photoUri': 'https://evil.test/image'})]):
            with self.assertRaises(places_photos.PhotoProviderError):
                places_photos.get_photos('abc')

    @patch.dict(os.environ, {}, clear=True)
    def test_missing_key(self):
        with self.assertRaises(RuntimeError):
            places_photos.get_photos('abc')

    def test_handler_origin_and_contract(self):
        def run(origin, confirmed=True):
            handler = object.__new__(server.Handler)
            payload = json.dumps({'place_id': 'abc', 'confirmed': confirmed}).encode()
            handler.headers = {'Host': f'localhost:{server.PORT}', 'Origin': origin, 'Content-Type': 'application/json', 'Content-Length': str(len(payload))}
            handler.path = '/api/places/photos'
            handler.rfile = io.BytesIO(payload)
            responses = []
            handler.json = lambda status, body: responses.append((status, body))
            handler.do_POST()
            return responses[0]
        with patch('server.places_photos.get_photos', return_value={'photos': []}) as call:
            self.assertEqual(run('https://evil.test')[0], 403)
            call.assert_not_called()
            self.assertEqual(run(f'http://localhost:{server.PORT}', False)[0], 400)
            call.assert_not_called()
            self.assertEqual(run(f'http://localhost:{server.PORT}'), (200, {'photos': []}))
            call.assert_called_once_with('abc')


if __name__ == '__main__':
    unittest.main()
