import unittest
from unittest.mock import patch

import research_source_discovery as discovery
import source_tools


class DiscoveryTests(unittest.TestCase):
    def test_navigation_robots_and_evidence(self):
        pages = {
            'https://example.com/robots.txt': ('text/plain', 'User-agent: *\nDisallow: /team\n'),
            'https://example.com/': ('text/html', '<p>Home</p><a href="/team">Team</a><a href="/legal">Impressum</a><a href="https://other.com/services">Services</a>'),
            'https://example.com/legal': ('text/html', '<h1>Legal</h1>'),
        }
        calls = []
        def fetch(url, allowed):
            self.assertTrue(allowed(url))
            calls.append(url)
            content_type, body = pages[url]
            return {'url': url, 'content_type': content_type, 'body': body}
        with patch.object(discovery, '_fetch', side_effect=fetch):
            result = discovery.discover('https://example.com/')
        self.assertEqual([p['url'] for p in result], ['https://example.com/', 'https://example.com/legal'])
        self.assertEqual(result[1]['text'], 'Legal')
        self.assertRegex(result[0]['observed_date'], r'^\d{4}-\d\d-\d\d$')
        self.assertEqual(len(calls), 3)

    def test_sitemap_only_policy_allows_discovery(self):
        calls = []
        def fetch(url, allowed):
            self.assertTrue(allowed(url))
            calls.append(url)
            if url.endswith('/robots.txt'):
                return {'url': url, 'content_type': 'text/plain',
                        'body': 'Sitemap: https://example.com/sitemap.xml\n'}
            return {'url': url, 'content_type': 'text/html', 'body': '<p>Home</p>'}
        with patch.object(discovery, '_fetch', side_effect=fetch):
            result = discovery.discover('https://example.com/')
        self.assertEqual([p['url'] for p in result], ['https://example.com/'])
        self.assertEqual(len(calls), 2)

    def test_sitemap_does_not_override_disallow(self):
        robots = {'url': 'https://example.com/robots.txt', 'content_type': 'text/plain',
                  'body': 'Sitemap: https://example.com/sitemap.xml\nUser-agent: *\nDisallow: /\n'}
        with patch.object(discovery, '_fetch', return_value=robots) as fetch:
            self.assertEqual(discovery.discover('https://example.com/'), [])
        self.assertEqual(fetch.call_count, 1)

    def test_invalid_robots_fails_closed(self):
        for content_type, body in [('text/html', 'User-agent: *'),
                                   ('text/plain', ''), ('text/plain', 'garbage'),
                                   ('text/plain', 'User-agent:'),
                                   ('text/plain', 'Sitemap: not-a-url')]:
            with self.subTest(body=body), patch.object(discovery, '_fetch', return_value={
                    'url': 'https://example.com/robots.txt', 'content_type': content_type, 'body': body}):
                with self.assertRaises(source_tools.SourceError):
                    discovery.discover('https://example.com')

    def test_limit_and_unsafe_seed(self):
        with self.assertRaises(ValueError):
            discovery.discover('https://example.com', limit=6)
        with self.assertRaises(source_tools.SourceError):
            discovery.discover('https://127.0.0.1')
        self.assertEqual(discovery.discover('anything', limit=0), [])

    def test_redirect_guard_before_connection(self):
        class Response:
            status = 302
            def getheader(self, name, default=None):
                return 'https://evil.example/team' if name == 'Location' else default
        class Connection:
            def request(self, *args, **kwargs): pass
            def getresponse(self): return Response()
            def close(self): pass
        with patch.object(source_tools, '_addresses', return_value=[('family', 'address')]) as addresses, patch.object(source_tools, '_PinnedHTTPSConnection', return_value=Connection()):
            with self.assertRaises(source_tools.SourceError):
                discovery._fetch('https://example.com/', lambda u: u.startswith('https://example.com/'))
        self.assertEqual(addresses.call_count, 1)


if __name__ == '__main__':
    unittest.main()
