import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
from core.agent import Agent
from tests.test_loop import call

class TestRC2(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.agent = Agent(self.root, approve=lambda _: True)
        (self.root/'a.py').write_text('assert False\n')

    def test_plan_only_retried(self):
        plan = ({'content':'Vou corrigir'}, {})
        edit = call('edit_file', {'path':'a.py','old':'assert False','new':'assert True'})
        run = call('run_python', {'path':'a.py'})
        with patch.object(self.agent.llm,'chat',side_effect=[plan,edit,run,plan]):
            answer = ''.join(self.agent.generate('Corrija a.py e execute'))
        self.assertIn('"exit_code": 0',answer)
        self.assertNotIn('Validação incompleta',answer)

    def test_noop(self):
        result = self.agent.execute_tool('edit_file',{'path':'a.py','old':'assert False','new':'assert False'})
        self.assertFalse(result['result']['changed'])

    def test_repeat_without_change_not_executed(self):
        run = call('run_python',{'path':'a.py'})
        edit = call('edit_file',{'path':'a.py','old':'assert False','new':'assert False'})
        plan = ({'content':'Pronto'}, {})
        with patch.object(self.agent.llm,'chat',side_effect=[run,edit,run,plan,plan,plan,plan]), patch.object(self.agent.execution,'approve',return_value=True) as approve:
            answer = ''.join(self.agent.generate('Corrija e execute'))
        self.assertEqual(approve.call_count,1)
        self.assertIn('SemProgresso',answer)
        self.assertIn('Validação incompleta',answer)

    def test_traceback_tail(self):
        (self.root/'a.py').write_text('print("x"*10000)\nraise ValueError("MARCADOR_FINAL")')
        result = self.agent.execute_tool('run_python',{'path':'a.py'})['result']
        self.assertTrue(result['output_truncated'])
        self.assertIn('MARCADOR_FINAL',result['output'])

    def test_missing_run_after_edit(self):
        run = call('run_python',{'path':'a.py'})
        (self.root/'a.py').write_text('print(1)')
        edit = call('edit_file',{'path':'a.py','old':'print(1)','new':'print(2)'})
        plan = ({'content':'Pronto'}, {})
        with patch.object(self.agent.llm,'chat',side_effect=[run,edit,plan,plan,plan,plan]):
            answer = ''.join(self.agent.generate('Modifique e execute'))
        self.assertIn('Validação incompleta',answer)
