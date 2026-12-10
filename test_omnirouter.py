import json
import os
import sys
import types
import unittest
from unittest.mock import patch
import server

class OmniTests(unittest.TestCase):
    def test_missing_config_does_not_call_provider(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(server, 'post_provider') as p:
            with self.assertRaises(RuntimeError): server.extract_omnirouter('text')
            p.assert_not_called()

    def test_mock_gateway_and_evidence(self):
        content = json.dumps({'PTI':{'value':'Yes','evidence':'inspection'},'SGA':{'value':'Unknown','evidence':''},'GGA':{'value':'Unknown','evidence':''}})
        calls = []
        class APIError(Exception): pass
        class Client:
            def __init__(self, **kwargs): calls.append(kwargs); self.messages = self
            def create(self, **kwargs):
                calls.append(kwargs)
                return types.SimpleNamespace(stop_reason='end_turn', content=[types.SimpleNamespace(type='text', text=content)])
        sdk = types.SimpleNamespace(Anthropic=Client, APIError=APIError)
        with patch.dict(os.environ, {'ANTHROPIC_BASE_URL':'https://gateway.example/v1','ANTHROPIC_AUTH_TOKEN':'fake','EXTRACTION_MODEL':'bwt-sonnet'}, clear=True), patch.dict(sys.modules, {'anthropic':sdk}):
            self.assertEqual(server.extract_omnirouter('inspection offered')[0]['value'], 'Yes')
            self.assertEqual(calls[0]['base_url'], 'https://gateway.example/v1')
            self.assertEqual(calls[1]['model'], 'bwt-sonnet')
            with self.assertRaises(ValueError): server.extract_omnirouter('not supported')
    def test_top_level_list_rejected(self):
        with self.assertRaises(ValueError): server.validate_extraction('[]', 'test')

if __name__ == '__main__': unittest.main()
