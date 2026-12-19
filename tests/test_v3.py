import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from core.agent import Agent
from tests.test_loop import call

class TestV3(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.agent = Agent(self.root, approve=lambda _: True)

    def tool(self, name, **args):
        return self.agent.execute_tool(name, args)

    def test_create_edit_symbols_run(self):
        result = self.tool('write_file', path='a.py', content='def f():\n    return 1\nassert f() == 2\n')
        self.assertTrue(result['result']['verified'])
        self.assertEqual(self.tool('list_symbols', path='a.py')['result'][0]['name'], 'f')
        self.assertFalse(self.tool('run_python', path='a.py')['result']['passed'])
        self.assertTrue(self.tool('edit_file', path='a.py', old='return 1', new='return 2')['success'])
        self.assertTrue(self.tool('run_python', path='a.py')['result']['passed'])

    def test_protection(self):
        for path in ('../a.py', '.env', 'secrets/a.py'):
            self.assertFalse(self.tool('write_file', path=path, content='x')['success'])
        self.tool('write_file', path='a.py', content='x')
        self.assertFalse(self.tool('write_file', path='a.py', content='y')['success'])
        self.assertEqual((self.root/'a.py').read_text(), 'x')
        self.assertFalse(Agent(self.root).execute_tool('run_python', {'path':'a.py'})['success'])

    def test_agent_write_evidence(self):
        with patch.object(self.agent.llm, 'chat', side_effect=[call('write_file', {'path':'a.py','content':'print(1)'}), ({'content':'Criado.'}, {})]):
            answer = ''.join(self.agent.generate('Crie a.py'))
        self.assertIn('Registro real', answer)
        self.assertEqual((self.root/'a.py').read_text(), 'print(1)')
