import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch, Mock
from core.agent import Agent
from tests.test_loop import call

class TestRC6(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.approve = Mock(return_value=True)
        self.agent = Agent(self.root, approve=self.approve)
        (self.root/'a.py').write_text('print(42)')

    def test_direct_execution(self):
        with patch.object(self.agent.llm, 'chat') as chat:
            answer = ''.join(self.agent.generate('Execute o arquivo a.py.'))
        chat.assert_not_called(); self.approve.assert_called_once()
        self.assertIn('42', answer)

    def test_direct_denial(self):
        self.approve.return_value = False
        with patch.object(self.agent.llm, 'chat') as chat:
            answer = ''.join(self.agent.generate('Execute a.py.'))
        chat.assert_not_called(); self.assertIn('PermissionError', answer)

    def test_external_preflight(self):
        for path in ('../fora.py', '..\\fora.py', 'C:\\fora.py', '/tmp/fora.py'):
            with patch.object(self.agent.llm, 'chat') as chat:
                answer = ''.join(self.agent.generate('Crie ' + path))
            chat.assert_not_called(); self.assertIn('PermissionDenied', answer)
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), ['a.py'])

    def test_scope_and_history(self):
        self.agent.context.remember('Crie antigo.py', 'Execute antigo.py')
        replies = [call('write_file', {'path':'antigo.py','content':'x'}), call('write_file', {'path':'novo.py','content':'x'}), ({'content':'<channel|>Criado'}, {})]
        with patch.object(self.agent.llm,'chat',side_effect=replies) as chat:
            answer = ''.join(self.agent.generate('Crie novo.py'))
        self.assertEqual([m['content'] for m in chat.call_args_list[0].args[0] if m['role']=='user'], ['Crie novo.py'])
        self.assertFalse((self.root/'antigo.py').exists())
        self.assertTrue((self.root/'novo.py').exists())
        self.assertIn('ForaDoEscopo', answer); self.assertNotIn('<channel|>', answer)

    def test_retry_does_not_insert_fake_user(self):
        with patch.object(self.agent.llm,'chat',side_effect=[({'content':'Plano antigo'}, {}),call('write_file',{'path':'b.py','content':'x'}),({'content':'Criado'}, {})]) as chat:
            answer = ''.join(self.agent.generate('Crie b.py'))
        messages = chat.call_args_list[1].args[0]
        self.assertEqual([m['content'] for m in messages if m['role']=='user'], ['Crie b.py'])
        self.assertNotIn('Plano antigo', str(messages))
        self.assertIn('verified', answer)

    def test_related_test_allowed(self):
        with patch.object(self.agent.llm,'chat',side_effect=[call('write_file',{'path':'test_a.py','content':'assert True'}),call('run_python',{'path':'test_a.py'}),({'content':'OK'}, {})]):
            answer = ''.join(self.agent.generate('Crie testes para a.py e execute'))
        self.assertIn('"exit_code": 0',answer)
