from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch,Mock
from workflow import credentials
from workflow.backends import OpenRouterBackend
from workflow.schemas import VerificationAdvice


class OpenRouterTests(unittest.TestCase):
    def test_private_import_and_environment_separation(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/'key.md'; source.write_text('OpenRouter key: sk-or-v1-NOT_A_REAL_KEY')
            with patch.object(credentials,'OPENROUTER_KEY_FILE',Path(tmp)/'.secrets/openrouter.key'):
                credentials.import_openrouter_key(source)
                self.assertEqual(credentials.openrouter_api_key(),'sk-or-v1-NOT_A_REAL_KEY')
                self.assertTrue(credentials.openrouter_key_configured())

    def test_provider_error_cannot_expose_credentials(self):
        with patch('workflow.backends.openrouter_api_key',return_value='sk-or-v1-FAKE_SECRET'),patch('openai.OpenAI') as client:
            client.return_value.chat.completions.create.side_effect=RuntimeError('leaked sk-or-v1-FAKE_SECRET')
            backend=OpenRouterBackend('openai/gpt-5.1',1000,1)
            with self.assertRaises(RuntimeError) as result:
                backend.invoke('CA',VerificationAdvice,[])
            self.assertNotIn('FAKE_SECRET',str(result.exception))
            self.assertEqual(client.call_args.kwargs['base_url'],'https://openrouter.ai/api/v1')
