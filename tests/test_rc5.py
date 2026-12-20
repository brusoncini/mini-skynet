import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from core.agent import Agent
from core.recovery import Recovery
from tests.test_loop import call

class TestRC5(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.agent = Agent(self.root, approve=lambda _: True)
        (self.root/'a.py').write_text('assert True\n')

    def test_read_only_blocks_even_unadvertised_calls(self):
        prompt = 'Analise a.py sem criar, modificar ou excluir nenhum arquivo.'
        with patch.object(self.agent.llm, 'chat', side_effect=[call('write_file', {'path':'b.py','content':'x'}), call('run_python', {'path':'a.py'}), ({'content':'Diagnóstico'}, {})]) as chat:
            answer = ''.join(self.agent.generate(prompt))
        self.assertFalse((self.root/'b.py').exists())
        self.assertIn('ModoSomenteLeitura', answer)
        self.assertNotIn('Validação incompleta', answer)
        self.assertEqual(len(chat.call_args_list[0].args[1]), 4)

    def test_conditional_success_no_write(self):
        with patch.object(self.agent.llm, 'chat', side_effect=[call('run_python', {'path':'a.py'}), ({'content':'thought\nTudo correto'}, {})]):
            answer = ''.join(self.agent.generate('Verifique os testes. Corrija apenas se houver falhas.'))
        self.assertTrue(answer.startswith('Tudo correto'))
        self.assertNotIn('Validação incompleta', answer)

    def test_conditional_failure_still_pending(self):
        r = Recovery(prompt='Corrija somente o necessário e execute os testes')
        r.observe('run_python', {'path':'a.py'}, {'success':True,'result':{'passed':False}})
        self.assertTrue(r.missing())

    def test_creation_required(self):
        self.assertTrue(Recovery(prompt='Crie um módulo financeiro.py').need_write)

    def test_transport_failure_keeps_evidence(self):
        with patch.object(self.agent.llm,'chat',side_effect=[call('write_file',{'path':'b.py','content':'print(1)'}), RuntimeError('Ollama: erro de teste')]):
            answer = ''.join(self.agent.generate('Crie b.py'))
        self.assertIn('Ollama: erro de teste',answer)
        self.assertIn('"verified": true',answer)
