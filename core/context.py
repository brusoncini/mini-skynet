"""Histórico limitado por turnos completos; resultados locais não persistem."""
import json
from config.settings import MAX_HISTORY


def size(messages):
    return len(json.dumps(messages, ensure_ascii=False).encode('utf-8'))


class Context:
    def __init__(self):
        self.history = []

    def clear(self):
        self.history.clear()

    def prepare(self, system, prompt):
        current = [{'role': 'system', 'content': system},
                   {'role': 'user', 'content': prompt}]
        if size(current) > 6500:
            raise ValueError('Solicitação excede o orçamento de contexto.')
        history = self.history[:]
        while history and size(current + history) > 6500:
            history = history[2:]
        return current[:1] + history + current[1:]

    def remember(self, prompt, answer):
        self.history.extend([{'role': 'user', 'content': prompt},
                             {'role': 'assistant', 'content': answer}])
        self.history[:] = self.history[-MAX_HISTORY:]
        while self.history and size(self.history) > 4000:
            del self.history[:2]
