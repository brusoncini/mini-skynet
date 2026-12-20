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

    def prepare(self, system, prompt, isolated=False):
        current = [{'role': 'system', 'content': system},
                   {'role': 'user', 'content': prompt}]
        if size(current) > 6500:
            raise ValueError('Solicitação excede o orçamento de contexto.')
        history = [] if isolated else self.history[:]
        while history and size(current + history) > 6500:
            history = history[2:]
        return current[:1] + history + current[1:]

    def remember(self, prompt, answer, operational=False):
        if operational:
            answer = "Tarefa operacional encerrada. Consulte novamente os arquivos para verificar o estado atual."
        self.history.extend([{'role': 'user', 'content': prompt},
                             {'role': 'assistant', 'content': answer}])
        self.history[:] = self.history[-MAX_HISTORY:]
        while self.history and size(self.history) > 4000:
            del self.history[:2]


def compact_turn(base, messages, state, budget):
    """Descarta histórico e rodadas antigas completas, preservando a tarefa e a última rodada."""
    if size(messages) <= budget:
        return messages
    tail = messages[len(base):] if messages[:len(base)] == base else messages[3:]
    groups = []
    for msg in tail:
        if msg['role'] == 'assistant' or not groups:
            groups.append([])
        groups[-1].append(msg)
    prefix = [base[0], base[-1], {'role': 'user', 'content': state}]
    while len(groups) > 1 and size(prefix + [m for g in groups for m in g]) > budget:
        groups.pop(0)
    return prefix + [m for g in groups for m in g]
