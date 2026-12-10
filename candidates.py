"""Validation for explicitly reviewed station candidates."""
import math
from urllib.parse import urlsplit


def validate_candidate(data):
    if not isinstance(data, dict):
        raise ValueError('Candidate must be an object.')
    result = {}
    for key, limit in [('name', 250), ('address', 500), ('organization', 250), ('source', 2048)]:
        value = data.get(key, '')
        if not isinstance(value, str) or len(value.strip()) > limit:
            raise ValueError('Invalid ' + key)
        result[key] = value.strip()
    if not result['name'] or not result['address']:
        raise ValueError('Name and address are required.')
    if result['source']:
        url = urlsplit(result['source'])
        if url.scheme != 'https' or not url.hostname or url.username or url.password:
            raise ValueError('Source must be a public HTTPS URL.')
    lat, lng = data.get('lat'), data.get('lng')
    if lat is None and lng is None:
        result['coordinates'] = None
    else:
        if any(isinstance(x, bool) or not isinstance(x, (float, int)) or not math.isfinite(x) for x in (lat, lng)) or not (-90 <= lat <= 90 and -180 <= lng <= 180):
            raise ValueError('Provide valid latitude and longitude, or omit both.')
        result['coordinates'] = {'lat': lat, 'lng': lng}
    return result
