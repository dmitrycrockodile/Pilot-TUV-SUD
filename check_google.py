#!/usr/bin/env python3
"""Explicit, potentially billable connectivity checks against Google APIs."""
import argparse
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from local_config import load_env


def send(url, key, payload=None, mask=None):
    headers = {'X-Goog-Api-Key': key, 'Accept': 'application/json'}
    if mask:
        headers['X-Goog-FieldMask'] = mask
    if payload is not None:
        headers['Content-Type'] = 'application/json'
    req = urllib.request.Request(url, data=json.dumps(payload).encode() if payload is not None else None, headers=headers, method='POST' if payload is not None else 'GET')
    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            data = json.loads(response.read(1000000))
            return response.status, data
    except urllib.error.HTTPError as exc:
        # Never output the URL, response body, key, or provider error messages.
        return exc.code, None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return None, None


def check_all(key):
    origin = {'location': {'latLng': {'latitude': 49.0134, 'longitude': 12.1016}}}
    destination = {'location': {'latLng': {'latitude': 49.0160, 'longitude': 12.1040}}}
    checks = [
        ('Places API (New)', 'https://places.googleapis.com/v1/places:searchText', {'textQuery':'car inspection Regensburg', 'maxResultCount':1}, 'places.id', 'places'),
        ('Geocoding API v4', 'https://geocode.googleapis.com/v4/geocode/address/' + urllib.parse.quote('Regensburg Germany', safe=''), None, 'results.location', 'results'),
        ('Routes API', 'https://routes.googleapis.com/directions/v2:computeRoutes', {'origin':origin, 'destination':destination, 'travelMode':'DRIVE', 'routingPreference':'TRAFFIC_UNAWARE'}, 'routes.duration,routes.distanceMeters', 'routes'),
    ]
    failed = False
    for name, url, payload, mask, field in checks:
        status, data = send(url, key, payload, mask)
        if status and 200 <= status < 300 and isinstance(data, dict) and isinstance(data.get(field), list) and data[field]:
            print(f'{name}: PASS (HTTP {status}; a result was returned)')
        elif status and 200 <= status < 300:
            failed = True
            print(f'{name}: INCONCLUSIVE (HTTP {status}; no result returned)')
        else:
            failed = True
            advice = ' Check the API is enabled, billing, key restrictions and quotas.' if status in (401, 403, 429) else ' Check network and Google service configuration.'
            print(f'{name}: FAIL (HTTP {status if status is not None else "network/parse error"}).{advice}')
    return 1 if failed else 0


def main():
    parser = argparse.ArgumentParser(description='Check three Google APIs. Live checks may incur charges.')
    parser.add_argument('--live', action='store_true', help='Make three potentially billable Google API requests')
    args = parser.parse_args()
    load_env()
    key = os.environ.get('GOOGLE_MAPS_API_KEY', '').strip()
    if not key or key in ('your_actual_key_here', 'your-key-here'):
        print('Google key is not configured. Add GOOGLE_MAPS_API_KEY to .env or your environment.')
        return 2
    print('Google key is configured; its value will not be displayed.')
    if not args.live:
        print('No network calls made. Run with --live only after approving potential charges.')
        return 0
    return check_all(key)


if __name__ == '__main__':
    raise SystemExit(main())
