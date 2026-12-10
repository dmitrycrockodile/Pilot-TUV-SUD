"""Standalone Gemini Maps grounding client.

Set GEMINI_API_KEY and GEMINI_MAPS_MODEL in the server environment. Call
``ground_maps(prompt, provider_id, latitude=None, longitude=None)``. The
returned dict contains text, grounding_chunks, grounding_supports, and
location_match ("matched" or "unresolved"), and attribution_status
("unverified" or "ungrounded"). Chunks and supports retain the
provider's original fields and indices. A match only means that a returned
Maps place ID equals the selected provider ID; it is not proof that every
claim describes that place.

Consumers must display each source title and link with Google Maps attribution
immediately after its supported content, following Google's display rules.
Unresolved matches must not be presented as verified. No data is persisted.
"""
import http.client
import json
import math
import os
import re
from urllib.parse import urlsplit


class MapsGroundingError(Exception):
    """Safe-to-display failure; never contains provider responses or secrets."""


_MODEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")
_MAX_RESPONSE = 2_000_000


def _maps_url(value):
    if not isinstance(value, str) or len(value) > 4096 or any(ord(c) < 33 or ord(c) == 127 for c in value):
        return False
    try:
        url = urlsplit(value)
        host = url.hostname
        return (url.scheme == "https" and host in ("maps.google.com", "www.google.com", "google.com", "maps.app.goo.gl")
                and not url.username and not url.password and url.port in (None, 443)
                and (host not in ("www.google.com", "google.com") or url.path.startswith("/maps")))
    except ValueError:
        return False


def _has_review_attribution(value):
    if isinstance(value, dict):
        return any(('review' in str(k).lower() or 'author' in str(k).lower()) or _has_review_attribution(v)
                   for k, v in value.items())
    if isinstance(value, list):
        return any(_has_review_attribution(v) for v in value)
    return False


def _place_id(value):
    if not isinstance(value, str):
        return None
    return value[7:] if value.startswith("places/") else value


def ground_maps(prompt, provider_id, latitude=None, longitude=None):
    """Retrieve a single grounded answer; raises MapsGroundingError on failure.

    Coordinates are optional but must be supplied as a pair. Provider IDs must
    be Google Maps place IDs; an absent or nonmatching ID remains unresolved.
    The caller is responsible for authorization and for treating prompt and
    generated content as untrusted. Network timeout is 15 seconds per socket
    operation and responses are capped at 2 MB.
    """
    key = os.environ.get("GEMINI_API_KEY", "")
    model = os.environ.get("GEMINI_MAPS_MODEL", "")
    if not key or not _MODEL.fullmatch(model):
        raise MapsGroundingError("Gemini Maps configuration is missing or invalid")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 10000:
        raise MapsGroundingError("Invalid prompt")
    if provider_id is not None and (not isinstance(provider_id, str) or len(provider_id) > 512):
        raise MapsGroundingError("Invalid provider ID")
    payload = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
               "tools": [{"googleMaps": {}}],
               "generationConfig": {"responseModalities": ["TEXT"]}}
    if latitude is not None or longitude is not None:
        if any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x)
               for x in (latitude, longitude)) or not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            raise MapsGroundingError("Invalid coordinates")
        payload["toolConfig"] = {"retrievalConfig": {"latLng": {"latitude": latitude, "longitude": longitude}}}
    connection = None
    try:
        connection = http.client.HTTPSConnection("generativelanguage.googleapis.com", timeout=15)
        connection.request("POST", "/v1beta/models/" + model + ":generateContent",
                           body=json.dumps(payload).encode("utf-8"),
                           headers={"Content-Type": "application/json", "x-goog-api-key": key})
        response = connection.getresponse()
        if response.status != 200:
            raise MapsGroundingError("Gemini Maps provider request failed")
        raw = response.read(_MAX_RESPONSE + 1)
        if len(raw) > _MAX_RESPONSE:
            raise MapsGroundingError("Gemini Maps response exceeds size limit")
        data = json.loads(raw)
    except MapsGroundingError:
        raise
    except (OSError, http.client.HTTPException, ValueError, UnicodeError):
        raise MapsGroundingError("Gemini Maps provider request failed") from None
    finally:
        if connection is not None:
            connection.close()
    try:
        candidates = data["candidates"]
        candidate = candidates[0]
        if candidate.get("finishReason") != "STOP":
            raise ValueError()
        parts = candidate["content"]["parts"]
        if not parts or any(not isinstance(p, dict) or not isinstance(p.get("text"), str) for p in parts):
            raise ValueError()
        text = "".join(p["text"] for p in parts)
        metadata = candidate["groundingMetadata"]
        chunks = metadata["groundingChunks"]
        supports = metadata.get("groundingSupports", [])
        if not text.strip() or not isinstance(chunks, list) or not chunks or not isinstance(supports, list):
            raise ValueError()
        # Reject unsafe links rather than returning potentially clickable untrusted URLs.
        linked = []
        for chunk in chunks:
            maps = chunk.get("maps") if isinstance(chunk, dict) else None
            if not isinstance(maps, dict) or _has_review_attribution(chunk):
                raise ValueError()
            uri = maps.get("uri") or maps.get("googleMapsUri")
            if not _maps_url(uri) or not isinstance(maps.get("title"), str) or not maps["title"].strip():
                raise ValueError()
            # Both fields may be present; neither may carry an unsafe URL.
            if any(not _maps_url(maps[k]) for k in ("uri", "googleMapsUri") if k in maps):
                raise ValueError()
            linked.append(maps)
        for support in supports:
            if not isinstance(support, dict) or not isinstance(support.get("groundingChunkIndices"), list):
                raise ValueError()
            if any(type(i) is not int or i < 0 or i >= len(chunks) for i in support["groundingChunkIndices"]):
                raise ValueError()
        chosen = _place_id(provider_id)
        matched = bool(chosen) and any(_place_id(m.get("placeId")) == chosen for m in linked)
        return {"text": text, "grounding_chunks": chunks, "grounding_supports": supports,
                "location_match": "matched" if matched else "unresolved",
                "attribution_status": "unverified" if supports and all(s.get("groundingChunkIndices") and isinstance(s.get("segment"), dict) for s in supports) else "ungrounded"}
    except (KeyError, IndexError, TypeError, ValueError, AttributeError):
        raise MapsGroundingError("Gemini Maps response is incomplete or lacks safe attribution") from None
