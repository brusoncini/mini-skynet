"""Transporte Ollama: agrega chamadas nativas antes de executar qualquer ação."""
import json
import requests
from config.settings import MODEL, BASE_URL, TEMPERATURE, CONTEXT_SIZE, MAX_OUTPUT_TOKENS, REQUEST_TIMEOUT


class LocalLLM:
    def __init__(self):
        self.model = MODEL
        self.base_url = BASE_URL

    def chat(self, messages, tools, on_text=None):
        payload = dict(model=self.model, messages=messages, tools=tools,
                       think=False, stream=True, options=dict(temperature=TEMPERATURE,
                       num_ctx=CONTEXT_SIZE, num_predict=MAX_OUTPUT_TOKENS))
        content, calls, final = [], [], None
        # Texto fica em buffer até sabermos se a rodada é uma chamada de ferramenta.
        with requests.post(f'{self.base_url}/api/chat', json=payload, stream=True,
                           timeout=REQUEST_TIMEOUT) as response:
            try:
                response.raise_for_status()
            except requests.HTTPError as error:
                raise RuntimeError(f'Ollama HTTP {response.status_code}: {response.text[:500]}') from error
            for line in response.iter_lines():
                if not line:
                    continue
                data = json.loads(line)
                if 'error' in data:
                    raise RuntimeError('Erro retornado pelo Ollama: ' + str(data['error'])[:500])
                msg = data.get('message', {})
                content.append(msg.get('content', ''))
                calls.extend(msg.get('tool_calls') or [])
                if data.get('done'):
                    final = data
                    break
        if final is None:
            raise RuntimeError('Resposta interrompida pelo servidor.')
        if final.get('done_reason') == 'length':
            raise RuntimeError('Limite de geração atingido; resposta incompleta.')
        message = {'role': 'assistant', 'content': ''.join(content)}
        if calls:
            message['tool_calls'] = calls
        return message, final
