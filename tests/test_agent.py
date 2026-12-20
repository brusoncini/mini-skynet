
import unittest
import tempfile

from pathlib import Path
from core.agent import Agent


class TestAgent(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.workspace = Path(self.temp.name)

        (self.workspace / "calculadora.py").write_text(
            "def somar(a, b):\n    return a + b\n",
            encoding="utf-8"
        )

        self.agent = Agent(self.workspace)

    def test_registered_tools(self):
        tools = self.agent.get_available_tools()

        names = {tool["name"] for tool in tools}

        self.assertEqual(
            names,
            {"list_files", "read_file", "search_code", "list_symbols", "write_file", "edit_file", "run_python"}
        )

    def test_execute_list_files(self):
        result = self.agent.execute_tool(
            "list_files",
            {}
        )

        self.assertTrue(result["success"])

    def test_execute_read_file(self):
        result = self.agent.execute_tool(
            "read_file",
            {"path": "calculadora.py"}
        )

        self.assertTrue(result["success"])
        self.assertIn(
            "def somar",
            result["result"]["content"]
        )

    def test_execute_search_code(self):
        result = self.agent.execute_tool(
            "search_code",
            {"query": "somar"}
        )

        self.assertTrue(result["success"])
        self.assertEqual(len(result["result"]), 1)

    def test_block_unknown_tool(self):
        result = self.agent.execute_tool(
            "execute_command",
            {"command": "dir"}
        )

        self.assertFalse(result["success"])

    def test_block_invalid_arguments(self):
        result = self.agent.execute_tool(
            "read_file",
            {"invalid": "teste"}
        )

        self.assertFalse(result["success"])

    def test_block_missing_arguments(self):
        result = self.agent.execute_tool(
            "read_file",
            {}
        )

        self.assertFalse(result["success"])

    def test_block_invalid_argument_type(self):
        result = self.agent.execute_tool(
            "read_file",
            {"path": 123}
        )

        self.assertFalse(result["success"])

    def test_block_external_access(self):
        result = self.agent.execute_tool(
            "read_file",
            {"path": "../main.py"}
        )

        self.assertFalse(result["success"])


if __name__ == "__main__":
    unittest.main()
