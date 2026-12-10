import http.client
import socket
import ssl
import unittest
from unittest.mock import Mock, patch

import source_tools as st


class Response:
    def __init__(self, status=200, headers=None, body=b''):
        self.status = status
        self.headers = headers or {}
        self.body = body

    def getheader(self, name, default=None):
        return self.headers.get(name, default)

    def read(self, size):
        return self.body[:size]


def record(address):
    family = socket.AF_INET6 if ':' in address else socket.AF_INET
    return (family, socket.SOCK_STREAM, 6, '', (address, 443))


class SourceToolsTests(unittest.TestCase):
    def test_clean_and_offline_discovery(self):
        html = '<h1>Hello &amp; welcome</h1><script>bad()</script><p>World</p><a href="/a#x"> A </a><a href="/a">dup</a><a href="http://bad.example">bad</a><a href="https://127.0.0.1/">private</a>'
        self.assertEqual(st.clean_html(html), 'Hello & welcome World A dup bad private')
        self.assertEqual(st.discover_from_html('https://example.com/list', html), ['https://example.com/a'])
        self.assertEqual(st.discover_from_html('https://example.com', html, limit=0), [])

    def test_url_rejections(self):
        for url in ['http://example.com', 'https://user@example.com', 'https://example.com:444', 'https://127.0.0.1', 'https://[::1]', 'https://localhost', 'https://example.com\\@evil.com', 'https://169.254.169.254']:
            with self.subTest(url=url), self.assertRaises(st.SourceError):
                st.collect_url(url)

    @patch('source_tools.socket.getaddrinfo')
    def test_dns_rejects_any_private_answer(self, dns):
        dns.return_value = [record('8.8.8.8'), record('10.0.0.1')]
        with patch('source_tools._PinnedHTTPSConnection') as conn, self.assertRaises(st.SourceError):
            st.collect_url('https://example.com')
        conn.assert_not_called()

    @patch('source_tools.socket.getaddrinfo', return_value=[record('8.8.8.8')])
    def test_collect_pins_address_and_cleans(self, dns):
        with patch('source_tools._PinnedHTTPSConnection') as cls:
            conn = cls.return_value
            conn.getresponse.return_value = Response(headers={'Content-Type': 'text/html'}, body=b'<p>Hi</p><style>bad</style>')
            self.assertEqual(st.collect_url('https://example.com/a#frag'), {'url': 'https://example.com/a', 'text': 'Hi'})
            cls.assert_called_once_with('example.com', (socket.AF_INET, ('8.8.8.8', 443)), 10)
            conn.close.assert_called_once()

    @patch('source_tools.socket.getaddrinfo', return_value=[record('8.8.8.8')])
    def test_redirect_to_private_and_http_blocked(self, dns):
        for target in ['https://127.0.0.1/', 'http://example.com/']:
            with self.subTest(target=target), patch('source_tools._PinnedHTTPSConnection') as cls:
                cls.return_value.getresponse.return_value = Response(302, {'Location': target})
                with self.assertRaises(st.SourceError):
                    st.collect_url('https://example.com')
                self.assertEqual(cls.call_count, 1)

    @patch('source_tools.socket.getaddrinfo')
    def test_redirect_dns_rechecked(self, dns):
        dns.side_effect = [[record('8.8.8.8')], [record('192.168.1.1')]]
        with patch('source_tools._PinnedHTTPSConnection') as cls:
            cls.return_value.getresponse.return_value = Response(302, {'Location': 'https://other.example/'})
            with self.assertRaises(st.SourceError):
                st.collect_url('https://example.com')
            self.assertEqual(cls.call_count, 1)

    @patch('source_tools.socket.getaddrinfo', return_value=[record('8.8.8.8')])
    def test_size_and_type_limits(self, dns):
        cases = [Response(headers={'Content-Type': 'text/html', 'Content-Length': '11'}), Response(headers={'Content-Type': 'text/plain'}, body=b'12345678901'), Response(headers={'Content-Type': 'application/pdf'}), Response(headers={'Content-Type': 'text/html', 'Content-Encoding': 'gzip'})]
        for response in cases:
            with self.subTest(response=response), patch('source_tools._PinnedHTTPSConnection') as cls:
                cls.return_value.getresponse.return_value = response
                with self.assertRaises(st.SourceError):
                    st.collect_url('https://example.com', max_bytes=10)

    def test_sanitized_dns_errors(self):
        for error, category in [(socket.gaierror('secret hostname'), 'dns'),
                                (socket.timeout('secret hostname'), 'timeout')]:
            with self.subTest(category=category), patch('source_tools.socket.getaddrinfo', side_effect=error), patch('source_tools._PinnedHTTPSConnection') as cls:
                with self.assertRaises(st.SourceError) as caught:
                    st.collect_url('https://example.com/private?token=secret')
                self.assertEqual(caught.exception.category, category)
                self.assertNotIn('secret', str(caught.exception))
                self.assertTrue(caught.exception.__suppress_context__)
                cls.assert_not_called()

    @patch('source_tools.socket.getaddrinfo', return_value=[record('8.8.8.8')])
    def test_sanitized_request_errors_and_cleanup(self, dns):
        cases = [(socket.timeout('secret'), 'timeout'),
                 (ssl.SSLError('secret'), 'tls'),
                 (OSError('secret'), 'connection'),
                 (http.client.HTTPException('secret'), 'http')]
        for error, category in cases:
            with self.subTest(category=category), patch('source_tools._PinnedHTTPSConnection') as cls:
                cls.return_value.getresponse.side_effect = error
                with self.assertRaises(st.SourceError) as caught:
                    st.collect_url('https://example.com/private?token=secret')
                self.assertEqual(caught.exception.category, category)
                self.assertNotIn('secret', str(caught.exception))
                self.assertTrue(caught.exception.__suppress_context__)
                cls.return_value.close.assert_called_once()

    @patch('source_tools.socket.getaddrinfo', return_value=[record('8.8.8.8')])
    def test_http_status_category(self, dns):
        with patch('source_tools._PinnedHTTPSConnection') as cls:
            cls.return_value.getresponse.return_value = Response(403)
            with self.assertRaises(st.SourceError) as caught:
                st.collect_url('https://example.com/?token=secret')
            self.assertEqual(caught.exception.category, 'http_status')
            self.assertIn('403', str(caught.exception))
            self.assertNotIn('secret', str(caught.exception))
            cls.return_value.close.assert_called_once()

    def test_provider_explicit_and_filtered(self):
        provider = Mock(return_value=['http://bad.example', 'https://example.com/a', 'https://example.com/a#x', 'https://10.0.0.1'])
        with self.assertRaises(st.SourceError):
            st.discover_with_provider('query')
        self.assertEqual(st.discover_with_provider('query', provider=provider), ['https://example.com/a'])
        provider.assert_called_once_with('query')

    def test_input_limits(self):
        with self.assertRaises(st.SourceError):
            st.clean_html('x' * (st.MAX_BYTES + 1))
        with self.assertRaises(st.SourceError):
            st.discover_from_html('https://example.com', '', limit=101)


if __name__ == '__main__':
    unittest.main()
