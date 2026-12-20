import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
from core.agent import Agent


def call(name, args):
    return {'role':'assistant','content':'','tool_calls':[{'function':{'name':name,'arguments':args}}]}, {}


class TestLoop(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        Path(temp.name, 'a.py').write_text('print(1)')
        self.agent = Agent(temp.name)

    def test_multiple_tools(self):
        with patch.object(self.agent.llm, 'chat', side_effect=[call('list_files', {}), call('read_file', {'path':'a.py'}), ({'content':'print(1)'}, {})]) as chat:
            self.assertEqual(''.join(self.agent.generate('Analise')), 'print(1)')
            self.assertEqual(chat.call_count, 3)
            self.assertEqual(self.agent.last_metrics['tool_calls'], 2)

    def test_repeat(self):
        with patch.object(self.agent.llm, 'chat', return_value=call('list_files', {})):
            with self.assertRaisesRegex(RuntimeError, 'repetida'):
                list(self.agent.generate('Analise'))
        self.assertEqual(self.agent.history, [])

    def test_denied(self):
        def reply(messages, tools):
            if messages[-1]['role'] == 'tool':
                self.assertIn('PermissionDenied', messages[-1]['content'])
                return {'content':'Acesso negado'}, {}
            return call('read_file', {'path':'../main.py'})
        with patch.object(self.agent.llm, 'chat', side_effect=reply):
            self.assertTrue(''.join(self.agent.generate('Leia')).startswith('Acesso negado'))

    def test_search_file(self):
        result = self.agent.execute_tool('search_code', {'query':'print','path':'a.py'})
        self.assertTrue(result['success'])
        self.assertEqual(len(result['result']), 1)
