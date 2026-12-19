"""Teste real opcional: MINI_SKYNET_LIVE=1 com Ollama em execução."""
import os
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from core.agent import Agent


@unittest.skipUnless(os.getenv('MINI_SKYNET_LIVE') == '1', 'Ollama real não habilitado')
class TestIntegration(unittest.TestCase):
    def test_native_chain(self):
        with TemporaryDirectory() as folder:
            Path(folder, 'amostra.py').write_text('MARCADOR = "OMEGA-835"', encoding='utf-8')
            agent = Agent(folder)
            answer = ''.join(agent.generate('Liste os arquivos do workspace, leia cada arquivo Python encontrado e informe o valor literal do marcador.'))
            self.assertIn('OMEGA-835', answer)
            self.assertGreaterEqual(agent.last_metrics['tool_calls'], 2)
