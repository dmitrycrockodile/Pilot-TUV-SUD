import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import check_google
from local_config import load_env

class ConfigTests(unittest.TestCase):
    def test_env_loading_does_not_override_environment(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'GOOGLE_MAPS_API_KEY':'existing'}, clear=True):
            path = Path(folder)/'.env'; path.write_text('GOOGLE_MAPS_API_KEY=secret\nOPENROUTER_MODEL="example/model"\n')
            load_env(path)
            self.assertEqual(os.environ['GOOGLE_MAPS_API_KEY'], 'existing')
            self.assertEqual(os.environ['OPENROUTER_MODEL'], 'example/model')
    def test_diagnostic_uses_mocked_requests(self):
        with patch.object(check_google, 'send', side_effect=[(200, {'places':[{}]}),(200, {'results':[{}]}),(200, {'routes':[{}]})]) as mock:
            self.assertEqual(check_google.check_all('fake'), 0)
            self.assertEqual(mock.call_count, 3)
    def test_empty_response_not_success(self):
        with patch.object(check_google, 'send', return_value=(200, {})):
            self.assertEqual(check_google.check_all('fake'), 1)

if __name__ == '__main__': unittest.main()
