
import requests


class LocalLLM:
    def __init__(self, model="qwen2.5-coder:7b"):
        self.model = model
        self.base_url = "http://localhost:11434"

    def generate(self, prompt):
        payload = {
            "model": self.model,
            "prompt": prompt,
            "system": (
                "Você é MINI SKYNET, uma inteligência artificial "
                "especializada em desenvolvimento de software. "
                "Responda em português brasileiro. "
                "Priorize precisão, segurança e qualidade de código. "
                "Reconheça quando não souber uma resposta."
            ),
            "stream": False,
            "options": {
                "temperature": 0.2,
                "num_ctx": 4096
            }
        }

        response = requests.post(
            f"{self.base_url}/api/generate",
            json=payload,
            timeout=180
        )

        response.raise_for_status()

        return response.json()["response"]
