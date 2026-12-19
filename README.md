# MINI SKYNET — 0.3.0

Agente local de programação com Qwen3 8B e Ollama. Mantém a interface e o histórico de sessão da versão anterior.

## Instalação (PowerShell)

```powershell
ollama pull qwen3:8b
python -m pip install -r requirements.txt
python -m unittest discover -v
python main.py
```

Preserve seu workspace, `.git` e `.venv` ao migrar. O ZIP contém uma cópia do código e da calculadora original, não o histórico Git.

## Ferramentas

- `list_files`, `read_file`, `search_code`: consulta ao workspace.
- `list_symbols`: funções e classes Python por AST.
- `write_file`: criação (padrão) ou substituição explícita, com verificação de bytes.
- `edit_file`: troca de trecho único, com verificação de escrita.
- `run_python`: execução de scripts e testes Python com aprovação humana, timeout de 30 segundos e saída limitada.

O registro real de escrita/execução é acrescentado à resposta pelo Python, não pelo modelo. O texto do modelo ainda pode conter alegações incorretas; confira o registro. O agente pode usar até 12 ferramentas por turno. Chamadas repetidas são bloqueadas, exceto após alteração bem-sucedida. Contexto de 8192 tokens; orçamento aproximado de 24000 bytes. Memória somente na sessão.

**Segurança:** execução de Python NÃO é sandbox: scripts podem acessar arquivos, rede e processos com os privilégios do usuário. Aprove apenas código revisado, preferencialmente em ambiente isolado. Timeout não garante encerramento de subprocessos descendentes. Escrita limitada ao workspace, sem proteção contra alterações concorrentes maliciosas. Não coloque segredos no workspace. Não há terminal arbitrário nem instalação automática de pacotes.

## Teste real opcional

```powershell
$env:MINI_SKYNET_LIVE = '1'
python -m unittest tests.test_integration -v
Remove-Item Env:MINI_SKYNET_LIVE
```

Teste manual: peça para listar funções de calculadora.py, criar um script novo, executá-lo e corrigir um erro. Confira os arquivos e o registro de ferramentas. Os testes locais simulam respostas do modelo; não comprovam sua autonomia real.

## Comandos

`/help`, `/clear`, `/stats`, `/status`, `/exit`.
