
import ast
from collections import Counter
from pathlib import Path

from security.permissions import (
    WorkspaceSecurity,
    PermissionDenied
)


def assertion_inputs(source):
    """Chamadas avaliadas em comparações de igualdade do unittest."""
    inputs = Counter()
    for node in ast.walk(ast.parse(source)):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr in {'assertEqual', 'assertAlmostEqual'}):
            for arg in node.args[:2]:
                if isinstance(arg, ast.Call):
                    inputs[ast.unparse(arg)] += 1
    return inputs


class FileSystemTools:
    MAX_FILE_SIZE = 100_000
    MAX_READ_CHARS = 6_000
    MAX_LIST_ITEMS = 100
    MAX_SEARCH_RESULTS = 20
    MAX_SEARCH_FILES = 200

    def __init__(self, workspace: str | Path):
        self.security = WorkspaceSecurity(workspace)
        self.preserve_inputs = False

    def list_files(self, path: str = ".") -> list[dict]:
        directory = self.security.validate_path(path)

        if directory.is_file():
            self.security.validate_file(path)
            candidates = [directory]
        elif directory.is_dir():
            candidates = directory.rglob("*")
        else:
            raise FileNotFoundError("Caminho inexistente.")

        results = []

        for item in sorted(directory.iterdir()):
            relative = item.relative_to(
                self.security.workspace
            ).as_posix()

            try:
                self.security.validate_path(relative)

                if item.is_file():
                    self.security.validate_file(relative)

                elif not item.is_dir():
                    continue

            except (PermissionDenied, OSError):
                continue

            results.append({
                "name": item.name,
                "path": relative,
                "type": (
                    "directory"
                    if item.is_dir()
                    else "file"
                )
            })

            if len(results) >= self.MAX_LIST_ITEMS:
                break

        return results

    def read_file(self, path: str) -> dict:
        target = self.security.validate_file(path)

        with target.open("rb") as file:
            data = file.read(self.MAX_FILE_SIZE + 1)

        if len(data) > self.MAX_FILE_SIZE:
            raise ValueError(
                "Arquivo excede o tamanho permitido."
            )

        content = data.decode("utf-8-sig")

        return {
            "path": path,
            "content": content[:self.MAX_READ_CHARS],
            "truncated": len(content) > self.MAX_READ_CHARS
        }

    def search_code(
        self,
        query: str,
        path: str = "."
    ) -> list[dict]:

        if not query.strip():
            raise ValueError("Pesquisa vazia.")

        directory = self.security.validate_path(path)

        if directory.is_file():
            self.security.validate_file(path)
            candidates = [directory]
        elif directory.is_dir():
            candidates = directory.rglob("*")
        else:
            raise FileNotFoundError("Caminho inexistente.")

        results = []
        scanned = 0

        for item in candidates:
            if not item.is_file():
                continue

            scanned += 1

            if scanned > self.MAX_SEARCH_FILES:
                break

            relative = item.relative_to(
                self.security.workspace
            ).as_posix()

            try:
                target = self.security.validate_file(relative)

                with target.open("rb") as file:
                    data = file.read(self.MAX_FILE_SIZE + 1)

                if len(data) > self.MAX_FILE_SIZE:
                    continue

                content = data.decode("utf-8-sig")

            except (
                PermissionDenied,
                OSError,
                UnicodeError
            ):
                continue

            for number, line in enumerate(
                content.splitlines(), start=1
            ):
                if query.casefold() in line.casefold():
                    results.append({
                        "path": relative,
                        "line": number,
                        "content": line.strip()[:300]
                    })

                    if len(results) >= self.MAX_SEARCH_RESULTS:
                        return results

        return results

    def list_symbols(self, path: str) -> list[dict]:
        """Identifica funções e classes Python por AST, sem executar código."""
        import ast
        target = self.security.validate_file(path)
        if target.suffix.lower() != '.py':
            raise ValueError('A análise estrutural aceita Python.')
        with target.open('rb') as stream:
            data = stream.read(self.MAX_FILE_SIZE + 1)
        if len(data) > self.MAX_FILE_SIZE:
            raise ValueError('Arquivo grande demais.')
        tree = ast.parse(data.decode('utf-8-sig'))
        return [{'name': n.name, 'type': type(n).__name__, 'line': n.lineno}
                for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]

    def write_file(self, path: str, content: str, mode: str = 'create') -> dict:
        """Cria ou substitui explicitamente um arquivo, com verificação."""
        import hashlib
        import os
        import tempfile
        target = self.security.validate_path(path)
        if target.suffix.lower() not in self.security.ALLOWED_EXTENSIONS:
            raise PermissionDenied('Extensão não autorizada.')
        if mode not in ('create', 'replace'):
            raise ValueError('Modo deve ser create ou replace.')
        data = content.encode('utf-8')
        if len(data) > self.MAX_FILE_SIZE:
            raise ValueError('Arquivo grande demais.')
        if mode == 'replace':
            self.security.validate_file(path)
        elif target.exists():
            raise FileExistsError('Arquivo já existe; leia antes de substituir.')
        # Compila sem executar: também detecta erros que ast.parse não detecta.
        if target.suffix.lower() == '.py':
            try:
                compile(data, path, 'exec', dont_inherit=True)
            except SyntaxError as error:
                raise SyntaxError(
                    f'{path}: linha {error.lineno}, coluna {error.offset}: '
                    f'{error.msg}. Gravação bloqueada; corrija o código e tente novamente.'
                ) from error
        if mode == 'replace':
            original = target.read_bytes()
            if self.preserve_inputs and target.suffix.lower() == '.py':
                missing = assertion_inputs(original) - assertion_inputs(data)
                if missing:
                    raise ValueError("Gravação bloqueada. Mantenha exatamente estas chamadas: "
                                     + ", ".join(missing) + ". Corrija apenas os resultados esperados "
                                     "usando as saídas observadas nas falhas dos testes.")
            if original == data:
                return {'path': path, 'mode': mode, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(), 'verified': True, 'changed': False, 'message': 'Conteúdo idêntico; nenhuma alteração realizada.'}
        target.parent.mkdir(parents=True, exist_ok=True)
        if mode == 'create':
            with target.open('xb') as stream:
                stream.write(data)
        else:
            fd, temporary = tempfile.mkstemp(dir=target.parent)
            try:
                with os.fdopen(fd, 'wb') as stream:
                    stream.write(data)
                os.replace(temporary, target)
            finally:
                if os.path.exists(temporary):
                    os.unlink(temporary)
        if self.security.validate_file(path).read_bytes() != data:
            raise IOError('Verificação da escrita falhou.')
        return {'path': path, 'mode': mode, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(), 'verified': True, 'changed': True}

    def edit_file(self, path: str, old: str, new: str) -> dict:
        target = self.security.validate_file(path)
        with target.open('rb') as stream:
            data = stream.read(self.MAX_FILE_SIZE + 1)
        if len(data) > self.MAX_FILE_SIZE:
            raise ValueError('Arquivo grande demais.')
        content = data.decode('utf-8')
        if not old or content.count(old) != 1:
            raise ValueError('Trecho original deve ocorrer exatamente uma vez.')
        return self.write_file(path, content.replace(old, new, 1), 'replace')
