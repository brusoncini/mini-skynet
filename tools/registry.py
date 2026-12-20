
import inspect

from collections.abc import Callable
from typing import Any


class ToolRegistry:
    """Gerencia as ferramentas disponíveis para o agente."""

    def __init__(self):
        self._tools: dict[str, dict] = {}

    def register(
        self,
        name: str,
        description: str,
        function: Callable,
        parameters: dict
    ) -> None:

        if name in self._tools:
            raise ValueError(
                f"Ferramenta já registrada: {name}"
            )

        self._tools[name] = {
            "name": name,
            "description": description,
            "function": function,
            "parameters": parameters
        }

    def get_tools(self) -> list[dict]:
        """Retorna as ferramentas sem expor funções Python."""

        return [
            {
                "name": tool["name"],
                "description": tool["description"],
                "parameters": tool["parameters"]
            }
            for tool in self._tools.values()
        ]

    def native_tools(self):
        return [{"type": "function", "function": {"name": t["name"],
                 "description": t["description"], "parameters": {"type": "object",
                 "properties": {k: {"type": v["type"], **({"enum": ["create", "replace"]} if k == "mode" else {}), **({"default": v["default"]} if "default" in v else {})} for k, v in t["parameters"].items()},
                 "required": [k for k, v in t["parameters"].items() if v["required"]],
                 "additionalProperties": False}}} for t in self.get_tools()]

    def execute(
        self,
        name: str,
        arguments: dict
    ) -> dict[str, Any]:

        if not isinstance(name, str) or name not in self._tools:
            return {
                "success": False,
                "error": "Ferramenta não autorizada."
            }

        if not isinstance(arguments, dict):
            return {
                "success": False,
                "error": "Argumentos inválidos."
            }

        function = self._tools[name]["function"]

        try:
            signature = inspect.signature(function)
            signature.bind(**arguments)

            for key, value in arguments.items():
                if not isinstance(value, str):
                    raise ValueError(
                        "Os argumentos devem ser textos."
                    )

                if len(value) > (12000 if key in {"content", "old", "new"} else 1000):
                    raise ValueError(
                        "Argumento excede o limite permitido."
                    )

            result = function(**arguments)

            return {
                "success": True,
                "tool": name,
                "result": result
            }

        except Exception as error:
            return {
                "success": False,
                "tool": name,
                "error": type(error).__name__,
                "message": str(error)[:300]
            }
