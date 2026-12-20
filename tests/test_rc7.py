import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch, Mock
from core.agent import Agent
from core.recovery import Recovery
from tests.test_loop import call

class TestRC7(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.approve = Mock(return_value=True)
        self.agent = Agent(self.root, approve=self.approve)
        self.fs = self.agent.filesystem

    def test_invalid_create_no_side_effect(self):
        with self.assertRaises(SyntaxError):
            self.fs.write_file('sub/a.py', r'\"\"\"')
        self.assertFalse((self.root/'sub').exists())

    def test_invalid_replace_and_edit_preserve_bytes(self):
        self.fs.write_file('a.py', 'print(1)\n')
        before = (self.root/'a.py').read_bytes()
        with self.assertRaises(SyntaxError):
            self.fs.write_file('a.py', 'return 1', 'replace')
        with self.assertRaises(SyntaxError):
            self.fs.edit_file('a.py', 'print(1)', 'print(')
        self.assertEqual((self.root/'a.py').read_bytes(), before)

    def test_valid_runtime_error_not_executed(self):
        self.assertTrue(self.fs.write_file('a.py', 'raise RuntimeError("teste")')['verified'])
        self.approve.assert_not_called()

    def test_agent_recovers_syntax(self):
        replies = [call('write_file', {'path':'a.py','content':r'\"\"\"'}),
                   ({'content':'Pronto'}, {}),
                   call('write_file', {'path':'a.py','content':'"""Descrição"""\nprint(1)'}),
                   ({'content':'Criado'}, {})]
        with patch.object(self.agent.llm,'chat',side_effect=replies):
            answer = ''.join(self.agent.generate('Crie a.py'))
        self.assertIn('SyntaxError', answer)
        self.assertNotIn('Validação incompleta', answer)
        self.assertTrue((self.root/'a.py').exists())
        self.approve.assert_not_called()

    def test_pending_after_previous_success(self):
        replies = [call('write_file', {'path':'a.py','content':'x=1'}),
                   call('write_file', {'path':'a.py','content':'x=','mode':'replace'})] + [({'content':'Pronto'}, {})]*4
        with patch.object(self.agent.llm,'chat',side_effect=replies):
            answer = ''.join(self.agent.generate('Crie a.py'))
        self.assertIn('Validação incompleta', answer)
        self.assertIn('corrigir sintaxe', answer)
        self.assertEqual((self.root/'a.py').read_text(), 'x=1')

    def test_non_python_unchanged(self):
        self.assertTrue(self.fs.write_file('a.txt', 'not python !!!')['verified'])

    def test_comparison_hint_with_traceback_marker(self):
        output = 'self.assertAlmostEqual(convert(-2), 0)\r\n    ^^^\r\nAssertionError: -4.0 != 0'
        review = Recovery(prompt='Confira os valores esperados')
        self.assertIn('convert(-2) -> -4.0', review.comparison_hint(output))
        self.assertEqual(Recovery().comparison_hint(output), '')

    def test_empty_summary_after_write(self):
        replies = [call('write_file', {'path': 'a.py', 'content': 'x=1'}),
                   ({'content': '  '}, {})]
        with patch.object(self.agent.llm, 'chat', side_effect=replies):
            answer = ''.join(self.agent.generate('Crie a.py'))
        self.assertIn('Arquivos gravados: a.py', answer)
        self.assertNotIn('incompleta', answer)
        self.assertEqual(self.agent.last_metrics['tool_calls'], 1)
        self.assertEqual((self.root/'a.py').read_text(), 'x=1')

    def test_empty_summary_missing_run(self):
        replies = [call('write_file', {'path': 'a.py', 'content': 'x=1'})]
        with patch.object(self.agent.llm, 'chat', side_effect=replies + [({'content': None}, {})]*4):
            answer = ''.join(self.agent.generate('Crie e execute a.py'))
        self.assertIn('Validação incompleta', answer)
        self.assertIn('execução bem-sucedida', answer)
        self.approve.assert_not_called()

    def test_expected_values_review_preserves_inputs_in_instructions(self):
        with patch.object(self.agent.llm, 'chat', return_value=({'content': 'OK'}, {})) as chat:
            list(self.agent.generate('Analise os valores esperados e corrija somente o necessário.'))
        self.assertIn('Preserve todas as entradas originais', chat.call_args.args[0][0]['content'])

    def test_review_blocks_input_change_and_accepts_expected_value_fix(self):
        original = 'self.assertAlmostEqual(convert(12), 0)'
        fixed = 'self.assertAlmostEqual(convert(12), 24)'
        self.fs.write_file('test_a.py', original)
        replies = [
            call('write_file', {'path': 'test_a.py', 'mode': 'replace',
                                'content': 'self.assertAlmostEqual(convert(0), 0)'}),
            call('edit_file', {'path': 'test_a.py', 'old': original, 'new': fixed}),
            ({'content': 'OK'}, {})]
        with patch.object(self.agent.llm, 'chat', side_effect=replies):
            answer = ''.join(self.agent.generate('Corrija os valores esperados em test_a.py'))
        self.assertIn('Gravação bloqueada', answer)
        self.assertEqual((self.root/'test_a.py').read_text(), fixed)
        self.assertFalse(self.fs.preserve_inputs)
