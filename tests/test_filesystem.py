
import unittest
import tempfile
from pathlib import Path

from tools.filesystem import FileSystemTools
from security.permissions import PermissionDenied


class TestFileSystemTools(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.workspace = Path(self.temp.name)

        (self.workspace / "teste.py").write_text(
            "def somar(a, b):\n    return a + b\n",
            encoding="utf-8"
        )

        (self.workspace / ".env").write_text(
            "TOKEN=teste_ficticio",
            encoding="utf-8"
        )

        self.tools = FileSystemTools(self.workspace)

    def test_list_files(self):
        files = self.tools.list_files()
        names = [file["name"] for file in files]

        self.assertIn("teste.py", names)
        self.assertNotIn(".env", names)

    def test_read_file(self):
        result = self.tools.read_file("teste.py")

        self.assertIn("def somar", result["content"])

    def test_search_code(self):
        results = self.tools.search_code("somar")

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["line"], 1)

    def test_block_parent_directory(self):
        with self.assertRaises(PermissionDenied):
            self.tools.read_file("../main.py")

    def test_block_absolute_path(self):
        with self.assertRaises(PermissionDenied):
            self.tools.read_file(
                str(self.workspace / "teste.py")
            )

    def test_block_env(self):
        with self.assertRaises(PermissionDenied):
            self.tools.read_file(".env")

    def test_block_extension(self):
        (self.workspace / "programa.exe").touch()

        with self.assertRaises(PermissionDenied):
            self.tools.read_file("programa.exe")

    def test_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            self.tools.read_file("inexistente.py")


if __name__ == "__main__":
    unittest.main()
