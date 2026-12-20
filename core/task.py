"""Escopo local de uma tarefa; não reutiliza permissões do histórico."""
import re
from pathlib import PureWindowsPath

PATH = re.compile(r'(?<![\w])(?:[A-Za-z]:)?[\w./\\-]+\.(?:py|js|ts|json|md|txt|yaml|yml|toml|html|css|sql|java|cpp|c|h|cs|go|rs|php)\b', re.I)

class Task:
    def __init__(self, prompt, security, recovery):
        self.security = security
        self.paths = {p.replace('\\', '/') for p in PATH.findall(prompt)}
        self.recovery = recovery
        self.tests = bool(re.search(r'\btestes?\b|\bunit[aá]rios\b', prompt, re.I))
        self.direct = re.fullmatch(r'\s*(?:execute|rode)\s+(?:o arquivo\s+)?[`\"\']?([^\s`\"\']+\.py)[`\"\']?\s*\.?\s*', prompt, re.I)
        self.operational = bool(self.paths or recovery.need_write or recovery.need_run or recovery.read_only or recovery.conditional or re.match(r'\s*(analise|liste|verifique|leia|busque|quais arquivos)', prompt, re.I))

    def validate(self):
        for path in self.paths:
            self.security.validate_path(path)

    def permits(self, name, args):
        if name not in {'write_file', 'edit_file', 'run_python'} or not self.paths:
            return True
        if not isinstance(args, dict) or not isinstance(args.get('path'), str):
            return True  # registro valida tipos
        path = args['path'].replace('\\', '/')
        if path in self.paths:
            return True
        if self.tests:
            for target in self.paths:
                p = PureWindowsPath(target)
                for prefix in ('test_', 'testes_', 'teste_'):
                    if path == str(p.with_name(prefix + p.name)).replace('\\', '/'):
                        return True
        return False
