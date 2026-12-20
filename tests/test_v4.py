import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
from core.agent import Agent
from tests.test_loop import call


class TestV4(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.agent = Agent(self.root, approve=lambda _: True)
        (self.root / 'a.py').write_text('assert False\n', encoding='utf-8')

    def test_recovery_after_premature_answer(self):
        run = call('run_python', {'path': 'a.py'})
        edit = call('edit_file', {'path': 'a.py', 'old': 'assert False', 'new': 'assert 1 == 1'})
        with patch.object(self.agent.llm, 'chat', side_effect=[run, ({'content':'Pronto'}, {}), edit, run, ({'content':'Corrigido'}, {})]) as chat:
            answer = ''.join(self.agent.generate('Corrija e execute'))
        self.assertEqual(chat.call_count, 5)
        self.assertNotIn('Validação incompleta', answer)
        self.assertIn('"exit_code": 0', answer)

    def test_pending_after_reminders(self):
        with patch.object(self.agent.llm, 'chat', side_effect=[call('run_python', {'path':'a.py'})]+[({'content':'Pronto'}, {})]*4):
            answer = ''.join(self.agent.generate('Execute'))
        self.assertIn('Validação incompleta', answer)

    def test_denial_stops(self):
        agent = Agent(self.root)
        with patch.object(agent.llm, 'chat', return_value=call('run_python', {'path':'a.py'})) as chat:
            self.assertIn('Validação incompleta', ''.join(agent.generate('Execute')))
            self.assertEqual(chat.call_count, 1)

    def test_utf8(self):
        (self.root/'a.py').write_text('print("Subtração")', encoding='utf-8')
        result = self.agent.execute_tool('run_python', {'path':'a.py'})
        self.assertIn('Subtração', result['result']['output'])
