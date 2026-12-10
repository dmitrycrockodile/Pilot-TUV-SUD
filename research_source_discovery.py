"""Bounded, opt-in discovery of public same-host website evidence.

Website content is untrusted. A failed or unreadable robots policy fails closed.
"""
import http.client
import socket
import ssl
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

import source_tools
import profile_enrichment

USER_AGENT = 'PublicSourceCollector'
MAX_PAGES = 5
MAX_LINKS = 100
_KEYWORDS = ('impressum', 'kontakt', 'contact', 'team', 'about', 'ueber', 'über',
             'service', 'leistung', 'standort', 'location', 'filiale', 'branch')


def _fetch(url, allowed):
    """Fetch raw text using the collector's DNS validation and pinned TLS transport."""
    current = source_tools._url(url)
    for hop in range(4):
        if not allowed(current):
            raise source_tools.SourceError('Source URL is not allowed')
        parsed = urlsplit(current)
        addresses = source_tools._addresses(parsed.hostname)
        conn = None
        try:
            conn = source_tools._PinnedHTTPSConnection(parsed.hostname, addresses[0], 10)
            conn.request('GET', urlunsplit(('', '', parsed.path, parsed.query, '')),
                         headers={'User-Agent': USER_AGENT, 'Accept': 'text/html, text/plain',
                                  'Accept-Encoding': 'identity', 'Connection': 'close'})
            response = conn.getresponse()
            if response.status in (301, 302, 303, 307, 308):
                location = response.getheader('Location')
                if not location or hop == 3:
                    raise source_tools.SourceError('Invalid or excessive redirects')
                current = source_tools._url(urljoin(current, location))
                continue
            if response.status != 200:
                raise source_tools.SourceError('Source returned HTTP status %s' % response.status)
            content_type = response.getheader('Content-Type', '').split(';', 1)[0].strip().lower()
            if content_type not in ('text/html', 'text/plain') or response.getheader('Content-Encoding', 'identity').strip().lower() not in ('', 'identity'):
                raise source_tools.SourceError('Unsupported content type or encoding')
            length = response.getheader('Content-Length')
            if length is not None and (not length.isascii() or not length.isdigit() or int(length) > source_tools.MAX_BYTES):
                raise source_tools.SourceError('Invalid or excessive content length')
            data = response.read(source_tools.MAX_BYTES + 1)
            if len(data) > source_tools.MAX_BYTES:
                raise source_tools.SourceError('Source exceeds size limit')
            return {'url': current, 'body': data.decode('utf-8', errors='replace'), 'content_type': content_type}
        except (OSError, ssl.SSLError, http.client.HTTPException) as exc:
            raise source_tools.SourceError('Source request failed') from exc
        finally:
            if conn is not None:
                conn.close()
    raise source_tools.SourceError('Too many redirects')


class _Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.href = None
        self.label = []

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            self.href = next((v for k, v in attrs if k == 'href' and v), None)
            self.label = []

    def handle_data(self, data):
        if self.href is not None:
            self.label.append(data)

    def handle_endtag(self, tag):
        if tag == 'a' and self.href is not None:
            if len(self.links) < MAX_LINKS:
                self.links.append((self.href, ' '.join(self.label)))
            self.href = None


def discover(website, *, limit=MAX_PAGES):
    """Return up to five evidence dicts: url, text and UTC observed_date.

    Fetches robots.txt first; failure to retrieve it raises SourceError. Individual
    page failures are skipped. The seed counts toward the limit; candidate links
    are selected by URL or anchor text and stay on the exact original host.
    """
    if type(limit) is not int or not 0 <= limit <= MAX_PAGES:
        raise ValueError('limit must be between 0 and 5')
    if not limit:
        return []
    seed = source_tools._url(website)
    if not profile_enrichment.allowed_source(seed):
        raise source_tools.SourceError('Source domain is not allowed')
    host = urlsplit(seed).netloc
    def same_host(url):
        return urlsplit(url).netloc == host
    robots_url = 'https://' + host + '/robots.txt'
    robots = _fetch(robots_url, same_host)
    # A sitemap-only robots file is valid and contains no crawl restrictions.
    # Still reject HTML, empty bodies and unrecognizable policies rather than
    # treating an error response as permission to crawl.
    lines = robots['body'].lstrip('﻿').splitlines()
    recognized = False
    for line in lines:
        directive, sep, value = line.split('#', 1)[0].partition(':')
        directive, value = directive.strip().lower(), value.strip()
        if sep and directive == 'user-agent' and value:
            recognized = True
        elif sep and directive == 'sitemap' and value:
            try:
                parsed_sitemap = urlsplit(value)
                if parsed_sitemap.scheme.lower() in ('http', 'https') and parsed_sitemap.hostname:
                    recognized = True
            except ValueError:
                pass
    if robots['content_type'] != 'text/plain' or not recognized:
        raise source_tools.SourceError('Invalid robots policy')
    policy = RobotFileParser()
    policy.parse(lines)
    def allowed(url):
        return same_host(url) and policy.can_fetch(USER_AGENT, url)
    queue = [seed]
    seen = set()
    results = []
    attempts = 0
    # Bound failed pages as well as successful ones.
    while queue and len(results) < limit and attempts < MAX_PAGES:
        url = queue.pop(0)
        if url in seen or not allowed(url):
            continue
        seen.add(url)
        attempts += 1
        try:
            page = _fetch(url, allowed)
            final = page['url']
            if final != url and final in seen:
                continue
            seen.add(final)
            body = page['body']
            text = (source_tools.clean_html(body) if page['content_type'] == 'text/html'
                    else ' '.join(body.split()))
            results.append({'url': final, 'text': text,
                            'observed_date': datetime.now(timezone.utc).date().isoformat()})
            if page['content_type'] == 'text/html':
                parser = _Links()
                parser.feed(body)
                for href, label in parser.links:
                    if not any(word in (href + ' ' + label).lower() for word in _KEYWORDS):
                        continue
                    try:
                        candidate = source_tools._url(urljoin(final, href))
                    except (source_tools.SourceError, ValueError):
                        continue
                    if candidate not in seen and candidate not in queue and allowed(candidate):
                        queue.append(candidate)
                # Prefer legal, staff and service pages over incidental blog links.
                queue.sort(key=lambda item: (any(part in urlsplit(item).path.lower() for part in ('/blog/', '/news/', '/ratgeber/')),
                                             not any(part in urlsplit(item).path.lower() for part in ('impressum', 'team', 'leistung', 'service', 'uber-uns', 'ueber-uns'))))
        except (source_tools.SourceError, ValueError):
            continue
    return results
