import unittest
from core.context import Context

class TestContext(unittest.TestCase):
    def test_turns(self):
        ctx = Context()
        for i in range(20):
            ctx.remember(str(i), 'resposta')
        self.assertEqual(len(ctx.history), 10)
        self.assertEqual(ctx.prepare('sistema', 'nova')[-1]['content'], 'nova')
        ctx.clear()
        self.assertEqual(ctx.history, [])

    def test_large_prompt(self):
        with self.assertRaises(ValueError):
            Context().prepare('sistema', 'x'*7000)
