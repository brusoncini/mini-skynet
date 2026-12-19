import json
import unittest
from unittest.mock import patch, MagicMock
from core.llm import LocalLLM

class TestTransport(unittest.TestCase):
    def test_native_stream(self):
        chunks = [{'message': {'content':'', 'tool_calls':[{'function':{'name':'list_files','arguments':{'path':'.'}}}]}}, {'done':True,'eval_count':10}]
        with patch('core.llm.requests.post') as post:
            response = post.return_value.__enter__.return_value
            response.iter_lines.return_value = [json.dumps(x).encode() for x in chunks]
            message, metrics = LocalLLM().chat([], [])
            self.assertEqual(message['tool_calls'][0]['function']['name'], 'list_files')
            self.assertEqual(metrics['eval_count'], 10)
            self.assertTrue(post.call_args.kwargs['json']['stream'])

    def test_interrupted(self):
        with patch('core.llm.requests.post') as post:
            post.return_value.__enter__.return_value.iter_lines.return_value = []
            with self.assertRaises(RuntimeError):
                LocalLLM().chat([], [])
