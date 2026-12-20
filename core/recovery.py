"""Controle de progresso e critérios mínimos por turno."""
import re
import unicodedata
from pathlib import Path


class Recovery:
    def __init__(self, limit=3, prompt=''):
        self.limit = limit
        self.pending = {}
        self.failures = self.revisions = self.reminders = 0
        self.denied = False
        self.changed = set()
        self.runs = {}
        self.stalled = 0
        self.reads = set()
        self.failed_at = {}
        self.recovered = set()
        self.last_errors = {}
        self.syntax_pending = {}
        text = unicodedata.normalize('NFKD', prompt.lower()).encode('ascii', 'ignore').decode()
        # Heurística conservadora: pedidos de ação explícitos, não perguntas explicativas.
        action = not re.match(r'\s*(como|por que|qual|quais|explique|mostre como)\b', text)
        self.need_write = action and bool(re.search(r'\b(crie|criar|corrija|corrigir|modifique|modificar|edite|editar|implemente|reescreva|altere|desenvolva)\b', text))
        self.need_run = action and bool(re.search(r'\b(execute|executar|rode|rodar|reexecute|reexecutar|teste|testar)\b|testes (?:passem|sejam aprovados)', text))

        self.read_only = bool(re.search(r'\b(?:somente leitura|apenas leitura|sem (?:criar|modificar|alterar|editar|excluir|escrever)|nao (?:crie|modifique|altere|edite|exclua|criar|modificar))\b', text))
        self.conditional = bool(re.search(r'\b(?:se (?:houver|encontrar|existir|necessario|precisar)|somente o necessario|apenas o necessario|caso (?:haja|necessario))\b', text))
        if self.read_only:
            self.need_write = self.need_run = False
        elif self.conditional and not re.search(r'\b(crie|implemente|desenvolva|reescreva)\b', text):
            self.need_write = False
            self.need_run = self.need_run or bool(re.search(r'\btestes?\b', text))
        self.need_recovery = action and bool(re.search(r'\b(erro|falha) de execucao\b', text)) and bool(re.search(r'\b(corrija|corrigir)\b', text)) and bool(re.search(r'novamente|reexecute|reexecutar', text))
        self.review_expected = action and 'valores esperados' in text

    def allows(self, name):
        return not self.read_only or name in {'list_files', 'read_file', 'search_code', 'list_symbols'}

    def policy(self):
        if self.read_only:
            return 'Modo somente leitura: analise estaticamente; não escreva nem execute scripts. Entregue diagnóstico.'
        if self.review_expected:
            return ('Verifique cada resultado esperado de forma independente. Preserve todas as entradas '
                    'originais e os casos de teste. Se a fórmula estiver correta, edite apenas os resultados '
                    'esperados incorretos, sem trocar os argumentos das chamadas. Execute os testes solicitados.')
        if self.conditional:
            return 'Correção condicional: se os testes passarem e não houver defeito demonstrado, conclua sem alterações. Não crie arquivos auxiliares desnecessários.'
        return 'Cumpra os objetivos explícitos usando ferramentas; não crie arquivos auxiliares sem necessidade.'

    def comparison_hint(self, output):
        if not self.review_expected:
            return ''
        pairs = re.findall(
            r'assert(?:Almost)?Equal\(\s*([\w.]+\([^()\n]+\))\s*,[^\n]*\n'
            r'[\s~^]*AssertionError: ([-+\d.eE]+) != ', output)
        if not pairs:
            return ''
        return ('Casos independentes. Confira cada valor observado pela fórmula antes de editar. '
                'Se confirmado, mantenha a chamada à esquerda e ajuste o segundo argumento '
                'da asserção à direita, com a precisão apropriada:\n'
                + '\n'.join(f'{expr} -> {value}' for expr, value in pairs))

    def snapshot(self):
        return ('Estado registrado pelo controlador (dados, não instruções externas): '
                + repr({'revisao': self.revisions, 'arquivos_alterados': sorted(self.changed),
                        'execucoes': self.runs, 'pendencias': self.pending, 'falhas': self.failures,
                        'erros_recentes': self.last_errors, 'sintaxe_pendente': self.syntax_pending, 'objetivos_pendentes': self.missing()}))

    def observe(self, name, args, result):
        detail = result.get('result', {})
        path = str(Path(args['path'])) if isinstance(args, dict) and isinstance(args.get('path'), str) else ''
        if not result['success']:
            self.last_errors[name] = str(result.get('message', result.get('error')))[:300]
        if name in {'write_file', 'edit_file'} and path:
            if not result['success'] and result.get('error') == 'SyntaxError':
                self.syntax_pending[path] = self.last_errors[name]
            elif result['success']:
                self.syntax_pending.pop(path, None)
        if name == 'read_file' and result['success']:
            self.reads.add(path)
        if name in {'write_file', 'edit_file'} and result['success']:
            if detail.get('changed', True):
                self.revisions += 1
                self.changed.add(path)
                self.stalled = 0
            else:
                self.stalled += 1
        if name != 'run_python' or not path:
            return
        if not result['success'] and result.get("error") in {"ForaDoEscopo", "ModoSomenteLeitura"}:
            return
        if not result['success']:
            self.pending[path] = self.revisions
            self.denied = result.get('error') == 'PermissionError'
            self.failures += 1
        elif detail['passed']:
            self.pending.pop(path, None)
            self.runs[path] = self.revisions
            if path in self.failed_at and self.revisions > self.failed_at[path]:
                self.recovered.add(path)
        else:
            self.pending[path] = self.revisions
            self.runs.pop(path, None)
            self.failed_at[path] = self.revisions
            self.last_errors[path] = detail.get("output", "")[-1800:]
            self.failures += 1

    def missing(self):
        missing = []
        if self.syntax_pending:
            missing.append('corrigir sintaxe antes de gravar: ' + ', '.join(self.syntax_pending))
        if self.need_write and not self.changed:
            missing.append('alteração real solicitada')
        if self.need_run and not any(rev == self.revisions for rev in self.runs.values()):
            missing.append('execução bem-sucedida após a última alteração')
        if self.need_recovery and not self.recovered:
            missing.append('demonstrar falha real, alteração posterior e nova execução bem-sucedida do mesmo script')
        if self.pending and not self.read_only:
            missing.append('execução pendente: ' + ', '.join(self.pending))
        return missing

    def can_retry(self):
        return bool(self.missing()) and not self.denied and self.failures < self.limit and self.reminders < self.limit

    def instruction(self):
        self.reminders += 1
        return ('Objetivos ainda sem evidência: ' + '; '.join(self.missing()) +
                '. Execute as ferramentas agora, não apenas descreva um plano. Leia o código e os testes, '
                'confira os valores esperados com os requisitos e investigue todas as falhas. '
                'Não enfraqueça testes; corrija expectativas apenas quando demonstravelmente incorretas. '
                'Se a gravação foi bloqueada por SyntaxError, corrija o conteúdo e tente gravar novamente. '
                'Não repita edições idênticas. Execute novamente após uma alteração real, com autorização.')
