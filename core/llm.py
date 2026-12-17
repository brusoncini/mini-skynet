
import json
import time
import requests

from config.settings import (
    MODEL,
    BASE_URL,
    TEMPERATURE,
    CONTEXT_SIZE,
    MAX_HISTORY,
    MAX_OUTPUT_TOKENS,
    REQUEST_TIMEOUT,
    SYSTEM_PROMPT
)


class LocalLLM:

    def __init__(self):
        self.model = MODEL
        self.base_url = BASE_URL
        self.history = []
        self.last_metrics = {}

    def clear_memory(self):
        self.history.clear()

    def generate(self, prompt):
        messages = [
            {
                "role": "system",
                "content": SYSTEM_PROMPT
            },
            *self.history[-MAX_HISTORY:],
            {
                "role": "user",
                "content": prompt
            }
        ]

        payload = {
            "model": self.model,
            "messages": messages,
            "stream": True,
            "options": {
                "temperature": TEMPERATURE,
                "num_ctx": CONTEXT_SIZE,
                "num_predict": MAX_OUTPUT_TOKENS
            }
        }

        self.last_metrics = {}
        full_response = ""
        final_data = None
        start_time = time.perf_counter()

        with requests.post(
            f"{self.base_url}/api/chat",
            json=payload,
            stream=True,
            timeout=REQUEST_TIMEOUT
        ) as response:

            response.raise_for_status()

            for line in response.iter_lines():

                if not line:
                    continue

                data = json.loads(line)

                if "error" in data:
                    raise RuntimeError(data["error"])

                content = data.get(
                    "message", {}
                ).get("content", "")

                full_response += content

                if content:
                    yield content

                if data.get("done"):
                    final_data = data
                    break

        if final_data is None:
            raise RuntimeError(
                "Resposta interrompida pelo servidor."
            )

        self.history.extend([
            {
                "role": "user",
                "content": prompt
            },
            {
                "role": "assistant",
                "content": full_response
            }
        ])

        self.history = self.history[-MAX_HISTORY:]

        tokens = final_data.get("eval_count", 0)
        duration = final_data.get("eval_duration", 0)
        seconds = duration / 1_000_000_000

        self.last_metrics = {
            "tokens": tokens,
            "input_tokens": final_data.get(
                "prompt_eval_count", 0
            ),
            "generation_time": seconds,
            "total_time": (
                time.perf_counter() - start_time
            ),
            "tokens_per_second": (
                tokens / seconds if seconds else 0
            )
        }
