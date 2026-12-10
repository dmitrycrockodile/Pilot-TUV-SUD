"""Credential-gated candidate search; candidates always require human verification."""
import json
import math
import os
import urllib.request


DEFAULT_CENTER_LAT = 49.0195
DEFAULT_CENTER_LNG = 12.0974
DEFAULT_RADIUS_KM = 30.0
EARTH_RADIUS_KM = 6371.0088


def _number(value, name, minimum, maximum=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f'{name} must be a finite number.')
    if value < minimum or (maximum is not None and value > maximum):
        raise ValueError(f'{name} is out of range.')
    return float(value)


def geographic_counts(candidates):
    """Count candidates by geographic status without changing the list."""
    counts = {'inside': 0, 'outside': 0, 'unknown': 0}
    for candidate in candidates:
        status = candidate.get('geographic_status', 'unknown')
        counts[status if status in counts else 'unknown'] += 1
    return counts


def search_candidates(organization, region, *, center_lat=DEFAULT_CENTER_LAT,
                      center_lng=DEFAULT_CENTER_LNG, radius_km=DEFAULT_RADIUS_KM):
    if organization not in ('GTÜ', 'KÜS', 'FSP', 'TÜV NORD'):
        raise ValueError('Select a supported organization.')
    if not isinstance(region, str) or not region.strip() or len(region) > 120:
        raise ValueError('Enter a region (up to 120 characters).')
    center_lat = _number(center_lat, 'center_lat', -90, 90)
    center_lng = _number(center_lng, 'center_lng', -180, 180)
    radius_km = _number(radius_km, 'radius_km', 0, 500)
    if radius_km == 0:
        raise ValueError('radius_km must be greater than zero.')
    key = os.environ.get('GOOGLE_MAPS_API_KEY')
    if not key:
        raise RuntimeError('Configure GOOGLE_MAPS_API_KEY first. No request was sent.')
    payload = {'textQuery': f'{organization} Kfz Prüfstelle {region.strip()}', 'languageCode': 'de', 'maxResultCount': 20,
               'locationBias': {'circle': {'center': {'latitude': center_lat, 'longitude': center_lng},
                                          'radius': min(radius_km * 1000, 50000)}}}
    req = urllib.request.Request('https://places.googleapis.com/v1/places:searchText', data=json.dumps(payload).encode(), method='POST', headers={'Content-Type':'application/json', 'X-Goog-Api-Key':key, 'X-Goog-FieldMask':'places.id,places.displayName,places.formattedAddress,places.websiteUri,places.location'})
    with urllib.request.urlopen(req, timeout=30) as response:
        result = json.loads(response.read(1000000))
    candidates = []
    for place in result.get('places', []):
        location = place.get('location') or {}
        lat, lng = location.get('latitude'), location.get('longitude')
        distance = None
        status = 'unknown'
        try:
            lat_num = _number(lat, 'latitude', -90, 90)
            lng_num = _number(lng, 'longitude', -180, 180)
        except ValueError:
            pass
        else:
            lat1, lat2 = math.radians(center_lat), math.radians(lat_num)
            delta_lat = lat2 - lat1
            delta_lng = math.radians(lng_num - center_lng)
            a = math.sin(delta_lat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(delta_lng / 2) ** 2
            distance = 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(min(1.0, max(0.0, a))))
            status = 'inside' if distance <= radius_km else 'outside'
        candidates.append({'provider_id': place.get('id', ''), 'name': place.get('displayName', {}).get('text', ''), 'address': place.get('formattedAddress', ''), 'website': place.get('websiteUri', ''), 'lat': lat, 'lng': lng, 'query_organization': organization, 'verification': 'unverified', 'distance_km': distance, 'geographic_status': status})
    return candidates
