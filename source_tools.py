"""Opt-in public HTTPS collection and offline link discovery.

Discovery returns untrusted candidates, not a safety approval: collect_url resolves
and validates every destination again immediately before connecting.
"""
import http.client
import ipaddress
import re
import socket
import ssl
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urlunsplit

MAX_BYTES = 1_000_000
MAX_CANDIDATES = 100


class SourceError(ValueError):
    """A source is unsafe, invalid, or could not be collected.

    The optional category is a stable, non-sensitive collector failure code.
    """

    def __init__(self, message, category=None):
        super().__init__(message)
        self.category = category


def _public_ip(ip):
    if not ip.is_global or ip.is_multicast:
        return False
    if ip.version == 6:
        # Translation/tunneling prefixes can route to a non-public IPv4 target.
        if (ip.ipv4_mapped or ip.sixtofour or ip.teredo or
                ip in ipaddress.ip_network('64:ff9b::/96') or
                ip in ipaddress.ip_network('64:ff9b:1::/48')):
            return False
    return True


def _url(url):
    if not isinstance(url, str) or len(url) > 8192 or any(ord(c) <= 32 or ord(c) == 127 for c in url) or '\\' in url:
        raise SourceError('Invalid URL')
    try:
        p = urlsplit(url)
        if p.scheme.lower() != 'https' or not p.hostname or p.username is not None or p.password is not None or p.port not in (None, 443):
            raise SourceError('Only public HTTPS URLs on port 443 are allowed')
        host = p.hostname.encode('idna').decode('ascii').lower()
        if '%' in host or host.endswith('.') or not host:
            raise SourceError('Invalid hostname')
        try:
            ip = ipaddress.ip_address(host)
        except ValueError:
            # Reject ambiguous numeric IP forms and local-only names.
            if re.fullmatch(r'[0-9.x]+', host) or '.' not in host or host.endswith(('.localhost', '.local', '.internal')):
                raise SourceError('Invalid public hostname')
        else:
            if not _public_ip(ip):
                raise SourceError('Non-public address')
        netloc = '[' + host + ']' if ':' in host else host
        return urlunsplit(('https', netloc, p.path or '/', p.query, ''))
    except (ValueError, UnicodeError) as exc:
        raise SourceError('Invalid or unsafe URL') from exc


def _addresses(host):
    try:
        records = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        addresses = []
        for family, _, _, _, sockaddr in records:
            if family not in (socket.AF_INET, socket.AF_INET6):
                raise SourceError('Unsupported address family', 'dns')
            ip = ipaddress.ip_address(sockaddr[0])
            if not _public_ip(ip):
                raise SourceError('DNS returned a non-public address', 'unsafe_address')
            addresses.append((family, sockaddr))
        if not addresses:
            raise SourceError('DNS returned no addresses; check the hostname and DNS settings', 'dns')
        return addresses
    except SourceError:
        raise
    except socket.timeout:
        raise SourceError('DNS resolution timed out', 'timeout') from None
    except OSError:
        raise SourceError('DNS resolution failed; check the hostname and DNS settings', 'dns') from None
    except ValueError:
        raise SourceError('DNS resolution returned an invalid address', 'dns') from None


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, host, address, timeout):
        super().__init__(host, 443, timeout=timeout, context=ssl.create_default_context())
        self._address = address

    def connect(self):
        family, sockaddr = self._address
        sock = socket.socket(family, socket.SOCK_STREAM)
        try:
            sock.settimeout(self.timeout)
            sock.connect(sockaddr)
            self.sock = self._context.wrap_socket(sock, server_hostname=self.host)
        except BaseException:
            sock.close()
            raise


class _TextParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style', 'noscript', 'template', 'svg'):
            self.hidden += 1
        elif not self.hidden and tag in ('p', 'div', 'br', 'li', 'h1', 'h2', 'h3', 'h4', 'tr', 'section'):
            self.parts.append(' ')

    def handle_endtag(self, tag):
        if tag in ('script', 'style', 'noscript', 'template', 'svg') and self.hidden:
            self.hidden -= 1
        elif not self.hidden:
            self.parts.append(' ')

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def clean_html(html):
    """Extract whitespace-normalized visible text from a bounded HTML string."""
    if not isinstance(html, str) or len(html.encode('utf-8')) > MAX_BYTES:
        raise SourceError('HTML exceeds size limit or is not text')
    parser = _TextParser()
    parser.feed(html)
    return ' '.join(''.join(parser.parts).split())


def collect_url(url, *, max_bytes=MAX_BYTES, max_redirects=3, timeout=10, allowed_url=None):
    """Fetch public HTTPS HTML/text, returning {'url': final_url, 'text': text}.

    DNS is checked on each hop and the connection is pinned to a checked IP;
    TLS still authenticates the original hostname. No proxy is used.
    """
    if not isinstance(max_bytes, int) or not 0 < max_bytes <= MAX_BYTES or not isinstance(max_redirects, int) or not 0 <= max_redirects <= 10 or not 0 < timeout <= 30:
        raise SourceError('Invalid collection limits')
    current = _url(url)
    for hop in range(max_redirects + 1):
        if allowed_url is not None and not allowed_url(current):
            raise SourceError('Source domain is not allowed')
        p = urlsplit(current)
        addresses = _addresses(p.hostname)
        conn = None
        try:
            conn = _PinnedHTTPSConnection(p.hostname, addresses[0], timeout)
            conn.request('GET', urlunsplit(('', '', p.path, p.query, '')), headers={'Accept': 'text/html, text/plain', 'Accept-Encoding': 'identity', 'User-Agent': 'PublicSourceCollector/1.0', 'Connection': 'close'})
            response = conn.getresponse()
            if response.status in (301, 302, 303, 307, 308):
                location = response.getheader('Location')
                if not location or hop == max_redirects:
                    raise SourceError('Invalid or excessive redirects')
                current = _url(urljoin(current, location))
                continue
            if response.status != 200:
                status = response.status
                if isinstance(status, int) and 100 <= status <= 599:
                    raise SourceError('Source returned HTTP status %d; check source availability or access' % status, 'http_status')
                raise SourceError('Source returned an invalid HTTP status', 'http_status')
            content_type = response.getheader('Content-Type', '').split(';', 1)[0].strip().lower()
            if content_type not in ('text/html', 'text/plain') or response.getheader('Content-Encoding', 'identity').lower().strip() not in ('', 'identity'):
                raise SourceError('Unsupported content type or encoding')
            length = response.getheader('Content-Length')
            if length is not None and (not length.isascii() or not length.isdigit() or int(length) > max_bytes):
                raise SourceError('Invalid or excessive content length')
            data = response.read(max_bytes + 1)
            if len(data) > max_bytes:
                raise SourceError('Source exceeds size limit')
            text = data.decode('utf-8', errors='replace')
            return {'url': current, 'text': clean_html(text) if content_type == 'text/html' else ' '.join(text.split())}
        except socket.timeout:
            raise SourceError('Source request timed out; try again later', 'timeout') from None
        except ssl.SSLError:
            raise SourceError('TLS connection failed; check the source certificate and TLS configuration', 'tls') from None
        except OSError:
            raise SourceError('Source connection failed; check source availability', 'connection') from None
        except http.client.HTTPException:
            raise SourceError('Invalid or incomplete HTTP response from source', 'http') from None
        finally:
            if conn is not None:
                conn.close()
    raise SourceError('Too many redirects')


class _LinkParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            self.links.extend(value for name, value in attrs if name == 'href' and value)


def discover_from_html(seed_url, html, *, limit=MAX_CANDIDATES):
    """Extract deduplicated HTTPS candidate URLs from supplied listing HTML, offline."""
    base = _url(seed_url)
    if not isinstance(limit, int) or not 0 <= limit <= MAX_CANDIDATES:
        raise SourceError('Invalid candidate limit')
    if not isinstance(html, str) or len(html.encode('utf-8')) > MAX_BYTES:
        raise SourceError('HTML exceeds size limit or is not text')
    parser = _LinkParser()
    parser.feed(html)
    result = []
    seen = set()
    for link in parser.links:
        try:
            candidate = _url(urljoin(base, link))
        except (SourceError, ValueError):
            continue
        if candidate not in seen and len(result) < limit:
            seen.add(candidate)
            result.append(candidate)
    return result


def discover_with_provider(query, *, provider=None, limit=MAX_CANDIDATES):
    """Explicitly invoke a configured trusted callable provider(query) returning URLs.

    The provider is responsible for its own network security. Returned URLs are
    syntactically filtered only; collect_url must be used to fetch them safely.
    """
    if not callable(provider):
        raise SourceError('Search provider is not configured')
    if not isinstance(query, str) or not query.strip() or len(query) > 1000 or not isinstance(limit, int) or not 0 <= limit <= MAX_CANDIDATES:
        raise SourceError('Invalid search query or limit')
    result, seen = [], set()
    if limit == 0:
        return result
    # Bound consumption even if a provider returns an infinite iterator.
    from itertools import islice
    for url in islice(provider(query), MAX_CANDIDATES * 10):
        try:
            candidate = _url(url)
        except SourceError:
            continue
        if candidate not in seen:
            seen.add(candidate)
            result.append(candidate)
            if len(result) == limit:
                break
    return result
