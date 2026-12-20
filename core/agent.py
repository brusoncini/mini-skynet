import json
import re
import logging
from pathlib import Path

from tools.registry import ToolRegistry
from tools.filesystem import FileSystemTools
from core.llm import LocalLLM
from tools.execution import ExecutionTools
from core.context import Context, size, compact_turn
from core.recovery import Recovery
from core.task import Task
from security.permissions import PermissionDenied
import time
from config.settings import MAX_TOOL_CALLS, MAX_CONTEXT_BYTES, SYSTEM_PROMPT


class Agent:
    """Núcleo de gerenciamento das ferramentas."""

    def __init__(self, workspace: str | Path, approve=None):
        self.registry = ToolRegistry()
        self.filesystem = FileSystemTools(workspace)

        self.execution = ExecutionTools(self.filesystem.security, approve or (lambda _: False))
        self._register_tools()
        self.llm = LocalLLM()
        self.context = Context()
        self.last_metrics = {}

    def _register_tools(self) -> None:

        self.registry.register(
            name="list_files",
            description=(
                "Lista arquivos e diretórios autorizados "
                "dentro do workspace."
            ),
            function=self.filesystem.list_files,
            parameters={
                "path": {
                    "type": "string",
                    "required": False,
                    "default": "."
                }
            }
        )

        self.registry.register(
            name="read_file",
            description=(
                "Lê o conteúdo de um arquivo de código."
            ),
            function=self.filesystem.read_file,
            parameters={
                "path": {
                    "type": "string",
                    "required": True
                }
            }
        )

        self.registry.register(
            name="search_code",
            description=(
                "Pesquisa textos, funções e classes "
                "em um arquivo ou diretório autorizado."
            ),
            function=self.filesystem.search_code,
            parameters={
                "query": {
                    "type": "string",
                    "required": True
                },
                "path": {
                    "type": "string",
                    "required": False,
                    "default": "."
                }
            }
        )

        for name, description, fn, required, optional in [
            ('list_symbols', 'Lista funções e classes Python sem executar código.', self.filesystem.list_symbols, ['path'], {}),
            ('write_file', 'Cria arquivo real; replace substitui arquivo existente após leitura.', self.filesystem.write_file, ['path', 'content'], {'mode': 'create'}),
            ('edit_file', 'Substitui trecho textual único de arquivo existente.', self.filesystem.edit_file, ['path', 'old', 'new'], {}),
            ('run_python', 'Executa script Python ou arquivo de testes com aprovação humana.', self.execution.run_python, ['path'], {}),
        ]:
            self.registry.register(name, description, fn, {
                **{k: {'type': 'string', 'required': True} for k in required},
                **{k: {'type': 'string', 'required': False, 'default': v} for k, v in optional.items()}})

    def get_available_tools(self) -> list[dict]:
        return self.registry.get_tools()

    
    def execute_tool(
        self,
        name: str,
        arguments: dict
    ) -> dict:

        return self.registry.execute(
            name,
            arguments
        )

    @property
    def model(self):
        return self.llm.model

    @property
    def history(self):
        return self.context.history

    def clear_memory(self):
        self.context.clear()

    def generate(self, prompt):
        self.last_metrics = {}
        start = time.perf_counter()
        recovery = Recovery(prompt=prompt)
        task = Task(prompt, self.filesystem.security, recovery)
        messages = self.context.prepare(SYSTEM_PROMPT, prompt, isolated=task.operational)
        messages[0] = dict(messages[0], content=messages[0]['content'] + '\n' + recovery.policy())
        base = messages[:]
        tools = [t for t in self.registry.native_tools() if recovery.allows(t['function']['name'])]
        seen = set()
        evidence = []
        count = tokens = inputs = duration = 0
        def incomplete(reason):
            answer = "Validação incompleta: " + reason
            if evidence:
                answer += "\n\nRegistro real de ferramentas:\n" + "\n".join(evidence)
            self.context.remember(prompt, answer, operational=task.operational)
            self.last_metrics = dict(tokens=tokens, input_tokens=inputs, generation_time=duration, total_time=time.perf_counter()-start, tokens_per_second=tokens/duration if duration else 0, tool_calls=count)
            return answer

        try:
            task.validate()
        except PermissionDenied as error:
            evidence.append(f"- PermissionDenied: {error}")
            yield incomplete(str(error))
            return
        if task.direct and not recovery.read_only:
            path = task.direct.group(1)
            result = self.execute_tool('run_python', {'path': path})
            count = 1
            evidence.append('- run_python: ' + json.dumps(result, ensure_ascii=False))
            detail = result.get('result', {})
            if not result['success'] or not detail.get('passed'):
                yield incomplete(result.get('message', 'execução falhou'))
            else:
                answer = 'Execução concluída (exit code 0).\n' + detail['output'] + '\nRegistro real de ferramentas:\n' + evidence[0]
                self.context.remember(prompt, answer, operational=task.operational)
                self.last_metrics = dict(tokens=0, input_tokens=0, generation_time=0, total_time=time.perf_counter()-start, tokens_per_second=0, tool_calls=1)
                yield answer
            return
        for _ in range(MAX_TOOL_CALLS + 4):
            messages = compact_turn(base, messages, recovery.snapshot(), MAX_CONTEXT_BYTES)
            if size(messages) > MAX_CONTEXT_BYTES:
                yield incomplete("limite de contexto atingido; reduza o escopo da tarefa.")
                return
            try:
                message, metrics = self.llm.chat(messages, tools)
            except (RuntimeError, OSError) as error:
                yield incomplete(str(error))
                return
            tokens += metrics.get("eval_count", 0)
            inputs += metrics.get("prompt_eval_count", 0)
            duration += metrics.get("eval_duration", 0) / 1e9
            calls = message.get("tool_calls", [])
            if not calls:
                if recovery.can_retry() and count < MAX_TOOL_CALLS:
                    # Reinicia a rodada sem incorporar o plano textual do modelo.
                    reminder = recovery.instruction()
                    messages[0] = dict(messages[0], content=base[0]['content'] + '\n' + reminder + '\n' + recovery.snapshot())
                    base = [messages[0], *base[1:]]
                    continue
                answer = re.sub(r"^(?:\s*(?:thought\s*\n|<channel\|>))+", "", message.get("content") or "", flags=re.I)
                if not answer.strip():
                    if recovery.missing() or not (recovery.changed or recovery.runs):
                        yield incomplete("Modelo retornou resposta vazia. " + "; ".join(recovery.missing()))
                        return
                    answer = "O modelo não enviou um resumo."
                    if recovery.changed:
                        answer += "\nArquivos gravados: " + ", ".join(sorted(recovery.changed))
                    if recovery.runs:
                        answer += "\nExecuções com saída 0: " + ", ".join(sorted(recovery.runs))
                if recovery.missing():
                    answer = "Validação incompleta: " + "; ".join(recovery.missing()) + ". Consulte o registro real abaixo.\n\nResposta do modelo (não validada):\n" + answer
                if evidence:
                    answer += "\n\nRegistro real de ferramentas:\n" + "\n".join(evidence)
                self.context.remember(prompt, answer, operational=task.operational)
                self.last_metrics = dict(tokens=tokens, input_tokens=inputs,
                    generation_time=duration, total_time=time.perf_counter()-start,
                    tokens_per_second=tokens/duration if duration else 0, tool_calls=count)
                yield answer
                return
            if count + len(calls) > MAX_TOOL_CALLS:
                yield incomplete("limite de ferramentas atingido.")
                return
            messages.append(message)
            for call in calls:
                function = call.get("function", {})
                name, args = function.get("name"), function.get("arguments")
                key = json.dumps([name, args], sort_keys=True)
                if key in seen and not recovery.missing():
                    raise RuntimeError("Chamada repetida bloqueada; tarefa incompleta.")
                count += 1
                if not recovery.allows(name):
                    result = {"success": False, "error": "ModoSomenteLeitura", "message": "Ferramenta bloqueada pela política do turno."}
                elif not task.permits(name, args):
                    result = {"success": False, "error": "ForaDoEscopo", "message": "Arquivo não autorizado nesta tarefa."}
                elif key in seen and name in {"write_file", "edit_file", "run_python"}:
                    result = {"success": False, "error": "SemProgresso", "message": "Ação repetida sem alteração real. Leia código e testes e mude a estratégia."}
                else:
                    self.filesystem.preserve_inputs = recovery.review_expected
                    try:
                        result = self.execute_tool(name, args)
                    finally:
                        self.filesystem.preserve_inputs = False
                seen.add(key)
                if result.get("error") != "SemProgresso":
                    recovery.observe(name, args, result)
                if name in {"write_file", "edit_file"} and result["success"] and result.get("result", {}).get("changed", True):
                    seen.clear()
                detail = result.get("result", {})
                if name == "run_python" and result["success"] and not detail.get("passed"):
                    hint = recovery.comparison_hint(detail.get("output", ""))
                    if hint:
                        result = dict(result, orientacao=hint)
                if result["success"] and isinstance(detail, dict) and name in {"write_file", "edit_file", "run_python"}:
                    evidence.append(f"- {name}: {json.dumps(detail, ensure_ascii=False)}")
                elif not result["success"]:
                    evidence.append(f"- {name}: falhou ({result.get('error')}): {result.get('message', '')}")
                logging.getLogger(__name__).info("Ferramenta=%s sucesso=%s", name, result["success"])
                entry = {"role": "tool", "tool_name": name, "content": json.dumps(result, ensure_ascii=False)}
                messages.append(entry)
                if recovery.denied or recovery.failures >= recovery.limit:
                    answer = ("Validação incompleta: " + ("execução recusada pelo usuário" if recovery.denied else "limite de falhas atingido") + ".\n\nRegistro real de ferramentas:\n") + "\n".join(evidence)
                    self.context.remember(prompt, answer, operational=task.operational)
                    self.last_metrics = dict(tokens=tokens, input_tokens=inputs, generation_time=duration, total_time=time.perf_counter()-start, tokens_per_second=tokens/duration if duration else 0, tool_calls=count)
                    yield answer
                    return
        yield incomplete("limite de ciclos atingido.")
