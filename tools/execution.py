import subprocess
import sys
import tempfile
from pathlib import Path


class ExecutionTools:
    def __init__(self, security, approve):
        self.security = security
        self.approve = approve

    def run_python(self, path: str) -> dict:
        target = self.security.validate_file(path)
        if target.suffix.lower() != '.py':
            raise ValueError('Somente scripts Python.')
        if not self.approve(f'Executar {path}? Código pode acessar o sistema fora do workspace.'):
            raise PermissionError('Execução não autorizada pelo usuário.')
        with tempfile.TemporaryFile() as output:
            try:
                result = subprocess.run([sys.executable, '-u', str(target)], cwd=self.security.workspace,
                    stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT, timeout=30, shell=False)
                code = result.returncode
            except subprocess.TimeoutExpired:
                code = None
            output.seek(0)
            text = output.read(4000).decode('utf-8', errors='replace')
            return {'path': path, 'exit_code': code, 'passed': code == 0, 'output': text, 'timed_out': code is None}
