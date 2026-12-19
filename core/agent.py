import json
import logging
from pathlib import Path

from tools.registry import ToolRegistry
from tools.filesystem import FileSystemTools
from core.llm import LocalLLM
from tools.execution import ExecutionTools
from core.context import Context, size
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
        messages = self.context.prepare(SYSTEM_PROMPT, prompt)
        tools = self.registry.native_tools()
        seen = set()
        evidence = []
        count = tokens = inputs = duration = 0
        for _ in range(MAX_TOOL_CALLS + 1):
            if size(messages) > MAX_CONTEXT_BYTES:
                raise RuntimeError("Limite de contexto atingido; reduza o escopo da tarefa.")
            message, metrics = self.llm.chat(messages, tools)
            tokens += metrics.get("eval_count", 0)
            inputs += metrics.get("prompt_eval_count", 0)
            duration += metrics.get("eval_duration", 0) / 1e9
            calls = message.get("tool_calls", [])
            if not calls:
                answer = message.get("content", "")
                if not answer.strip():
                    raise RuntimeError("Modelo retornou resposta vazia.")
                if evidence:
                    answer += "\n\nRegistro real de ferramentas:\n" + "\n".join(evidence)
                self.context.remember(prompt, answer)
                self.last_metrics = dict(tokens=tokens, input_tokens=inputs,
                    generation_time=duration, total_time=time.perf_counter()-start,
                    tokens_per_second=tokens/duration if duration else 0, tool_calls=count)
                yield answer
                return
            if count + len(calls) > MAX_TOOL_CALLS:
                raise RuntimeError("Limite de ferramentas atingido; tarefa incompleta.")
            messages.append(message)
            for call in calls:
                function = call.get("function", {})
                name, args = function.get("name"), function.get("arguments")
                key = json.dumps([name, args], sort_keys=True)
                if key in seen:
                    raise RuntimeError("Chamada repetida bloqueada; tarefa incompleta.")
                seen.add(key)
                count += 1
                result = self.execute_tool(name, args)
                if name in {"write_file", "edit_file"} and result["success"]:
                    seen.clear()
                detail = result.get("result", {})
                if isinstance(detail, dict) and name in {"write_file", "edit_file", "run_python"}:
                    evidence.append(f"- {name}: {json.dumps(detail, ensure_ascii=False)}"[:700])
                elif not result["success"]:
                    evidence.append(f"- {name}: falhou ({result.get('error')})")
                logging.getLogger(__name__).info("Ferramenta=%s sucesso=%s", name, result["success"])
                entry = {"role": "tool", "tool_name": name, "content": json.dumps(result, ensure_ascii=False)}
                if size(messages + [entry]) > MAX_CONTEXT_BYTES:
                    raise RuntimeError("Resultado excede orçamento de contexto; solicite um trecho menor.")
                messages.append(entry)
        raise RuntimeError("Limite de ciclos atingido.")
