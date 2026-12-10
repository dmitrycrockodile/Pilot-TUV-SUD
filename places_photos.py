"""On-demand Google Places (New) photos; nothing is stored locally."""
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request


class PhotoProviderError(Exception):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


# Do not forward the API key across redirects, even if the provider changes behavior.
_opener = urllib.request.build_opener(NoRedirect())


def _get_json(url, key, field_mask=None):
    headers = {'X-Goog-Api-Key': key, 'Accept': 'application/json'}
    if field_mask:
        headers['X-Goog-FieldMask'] = field_mask
    try:
        with _opener.open(urllib.request.Request(url, headers=headers), timeout=15) as response:
            data = response.read(1_000_001)
        if len(data) > 1_000_000:
            raise PhotoProviderError('Google Places response was too large.')
        result = json.loads(data)
        if not isinstance(result, dict):
            raise ValueError()
        return result
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise PhotoProviderError('Google Places photo request failed.') from exc


def _image_url(value):
    if not isinstance(value, str) or len(value) > 8192 or any(ord(c) < 33 or ord(c) == 127 for c in value):
        return False
    try:
        url = urllib.parse.urlsplit(value)
        host = url.hostname or ''
        return (url.scheme == 'https' and re.fullmatch(r'[a-z0-9-]+(?:\.[a-z0-9-]+)*\.googleusercontent\.com', host) is not None
                and url.username is None and url.password is None and url.port in (None, 443)
                and not url.fragment and not any(k.lower() in ('key', 'api_key') for k, _ in urllib.parse.parse_qsl(url.query, keep_blank_values=True)))
    except ValueError:
        return False


def _author_uri(value):
    if not isinstance(value, str) or len(value) > 2048 or any(ord(c) < 33 or ord(c) == 127 for c in value):
        return ''
    try:
        url = urllib.parse.urlsplit(value)
        if url.scheme == 'https' and url.hostname and not url.username and not url.password and url.port in (None, 443):
            return value
    except ValueError:
        pass
    return ''


def get_photos(place_id):
    if not isinstance(place_id, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,256}', place_id):
        raise ValueError('Provide a valid Google place_id.')
    key = os.environ.get('GOOGLE_MAPS_API_KEY')
    if not key:
        raise RuntimeError('Configure GOOGLE_MAPS_API_KEY first. No request was sent.')
    base = 'https://places.googleapis.com/v1/places/' + place_id
    details = _get_json(base, key, 'photos.name,photos.authorAttributions,photos.googleMapsUri')
    photos = details.get('photos', [])
    if not isinstance(photos, list):
        raise PhotoProviderError('Invalid Google Places photo response.')
    result = []
    for photo in photos[:5]:
        if not isinstance(photo, dict):
            raise PhotoProviderError('Invalid Google Places photo response.')
        maps_uri = _author_uri(photo.get('googleMapsUri'))
        if not maps_uri or urllib.parse.urlsplit(maps_uri).hostname not in ('www.google.com', 'maps.google.com'):
            continue
        name = photo.get('name')
        if not isinstance(name, str) or not re.fullmatch(r'places/' + re.escape(place_id) + r'/photos/[A-Za-z0-9_-]{1,2048}', name):
            raise PhotoProviderError('Invalid Google Places photo reference.')
        media = _get_json('https://places.googleapis.com/v1/' + name + '/media?maxWidthPx=800&skipHttpRedirect=true', key)
        uri = media.get('photoUri')
        if not _image_url(uri):
            raise PhotoProviderError('Invalid Google Places image URL.')
        authors = photo.get('authorAttributions', [])
        if not isinstance(authors, list):
            raise PhotoProviderError('Invalid Google Places photo attribution.')
        attributions = []
        for author in authors[:20]:
            if isinstance(author, dict) and isinstance(author.get('displayName'), str):
                attributions.append({'display_name': author['displayName'][:500], 'uri': _author_uri(author.get('uri'))})
        result.append({'url': uri, 'google_maps_uri': maps_uri, 'attributions': attributions})
    return {'photos': result}


def image_bytes(url):
    """Fetch only a Google-returned URL, without redirects or credentials."""
    if not _image_url(url):
        raise ValueError('Invalid photo URL.')
    try:
        with _opener.open(urllib.request.Request(url, headers={'Accept': 'image/*'}), timeout=15) as response:
            media_type = response.headers.get_content_type()
            data = response.read(5_000_001)
        if media_type not in ('image/jpeg', 'image/png', 'image/webp', 'image/gif') or not data or len(data) > 5_000_000:
            raise PhotoProviderError('Unsupported or oversized Google photo.')
        return media_type, data
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise PhotoProviderError('Google photo download failed.') from exc


# Short-lived provenance only; image bytes are never cached.
import time
import threading
_recent = {}
_recent_lock = threading.Lock()

def remember_photo_urls(place_id, result):
    now = time.monotonic()
    with _recent_lock:
        for key, (expiry, _) in list(_recent.items()):
            if expiry < now:
                del _recent[key]
        if len(_recent) >= 256:
            _recent.pop(next(iter(_recent)))
        _recent[place_id] = (now + 300, {p['url'] for p in result['photos']})

def recent_photo_urls(place_id):
    with _recent_lock:
        expiry, urls = _recent.get(place_id, (0, set()))
        return set(urls) if expiry >= time.monotonic() else set()
