# 🤖 MINI SKYNET

![Python](https://img.shields.io/badge/Python-3.x-3776AB?logo=python&logoColor=white)
![Ollama](https://img.shields.io/badge/Ollama-local-111111)
![Gemma](https://img.shields.io/badge/Modelo-Gemma%204%2026B-4285F4)
![Versão](https://img.shields.io/badge/vers%C3%A3o-0.4.0--rc.7-blue)
![Status](https://img.shields.io/badge/status-em%20desenvolvimento-yellow)
![Projeto](https://img.shields.io/badge/tipo-projeto%20pessoal-purple)

**Agente de inteligência artificial local voltado para programação**, desenvolvido em Python e executado com **Gemma 4 26B via Ollama**.

O **MINI SKYNET** é um projeto pessoal de estudo e desenvolvimento de agentes de inteligência artificial local, com foco em programação, ferramentas verificáveis e evolução incremental baseada em testes.

O **MINI SKYNET** conversa em português, consulta arquivos de um workspace, identifica funções, escreve e edita código, executa scripts com autorização do usuário e tenta corrigir erros a partir dos resultados reais das ferramentas.

A proposta é desenvolver um assistente de programação **local, modular e verificável**, que não dependa de uma API de IA na nuvem para gerar respostas.

---

## 🚧 Status do projeto

***Em desenvolvimento — versão 0.4.0***

Funcionalidades já implementadas:

- Conversa em português brasileiro usando um modelo executado localmente.
- Listagem, leitura e busca de código dentro do workspace.
- Identificação de funções e classes Python por análise estrutural (AST).
- Criação e edição de arquivos, com confirmação de gravação e hash SHA-256.
- Validação preventiva da sintaxe de arquivos Python, antes de gravá-los.
- Execução de scripts e testes Python **somente após autorização humana**.
- Diagnóstico de falhas e tentativas de autocorreção.
- Proteção contra caminhos que saiam do workspace nas ferramentas de arquivos.
- Respeito a solicitações explícitas de análise sem modificação de arquivos.
- Histórico de conversa durante a sessão e comandos de gerenciamento.
- Testes automatizados e conjunto de benchmarks reproduzíveis.

---

## 🛠️ Tecnologias utilizadas

- **Python** — implementação do agente e ferramentas locais.
- **Ollama** — servidor local de inferência.
- **Gemma 4 26B (`gemma4:26b`)** — modelo de linguagem utilizado.
- **Requests** — comunicação HTTP com o Ollama.
- **Unittest** — testes automatizados.
- **Git / GitHub** — versionamento e distribuição do código.

---

## ▶️ Como rodar o projeto localmente

### 1. Pré-requisitos

Instale **Python**, **Git** e **Ollama**. O modelo de 26 bilhões de parâmetros exige recursos consideráveis; o desempenho depende do hardware e da memória disponíveis.

### 2. Clonar o repositório

```powershell
git clone https://github.com/brusoncini/mini-skynet.git

cd MINI_SKYNET
```

### 3. Baixar o modelo

```powershell
ollama pull gemma4:26b
```

Mantenha o Ollama em execução. O agente utiliza, por padrão, `http://localhost:11434`.

### 4. Criar o ambiente virtual

No **Windows PowerShell**:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 5. Iniciar o agente

```powershell
python main.py
```

O MINI SKYNET inicia uma interface de conversa no terminal.

---

## 💻 Exemplos de uso

Após iniciar o agente, você pode escrever solicitações como: listar arquivos, criar código, criar e executar testes unitários, investigar erros, analisar arquivos sem alterá-los, além de manter uma conversa em linguagem natural.

Quando uma tarefa exige executar Python, o sistema apresenta um pedido de autorização. O usuário pode **aprovar (`s`) ou recusar (`N`)**.

---

## 🧰 Ferramentas disponíveis

| Ferramenta | Função |
|---|---|
| `list_files` | Lista arquivos do workspace. |
| `read_file` | Lê o conteúdo de um arquivo. |
| `search_code` | Pesquisa trechos de código. |
| `list_symbols` | Localiza funções e classes Python. |
| `write_file` | Cria ou substitui arquivos. |
| `edit_file` | Edita um trecho específico. |
| `run_python` | Executa um script Python após autorização. |

O resultado real das operações é incluído na resposta quando aplicável. Mensagens geradas pelo modelo ainda podem conter erros: **confira o registro das ferramentas**.

---

## ⌨️ Comandos do terminal

| Comando | Descrição |
|---|---|
| `/help` | Exibe a ajuda. |
| `/clear` | Limpa o histórico da sessão. |
| `/stats` | Exibe métricas da última geração. |
| `/status` | Mostra a versão, o modelo e o estado da sessão. |
| `/exit` | Encerra o programa. |

---

## 🧪 Testes e benchmark

### Executar os testes automatizados

```powershell
python -m unittest discover -v
```

### Preparar o workspace de benchmark

```powershell
python benchmark/preparar.py
```

**Atenção:** o preparador foi desenvolvido para um **workspace vazio**. Não execute essa etapa sobre uma pasta com arquivos pessoais ou trabalhos que deseja preservar.

O projeto inclui cenários de validação para criação, edição, execução, recuperação de erros, precisão de cálculos, autorização humana, restrições de caminhos e codificação UTF-8.

Para executar a integração automatizada opcional com o Ollama real:

```powershell
$env:MINI_SKYNET_LIVE = '1'
python -m unittest tests.test_integration -v
Remove-Item Env:MINI_SKYNET_LIVE
```

---

## 📁 Estrutura do projeto

```text
MINI_SKYNET/
├── benchmark/       # Cenários e preparação dos benchmarks
├── config/          # Configurações e prompt do sistema
├── core/            # Agente, comunicação com modelo e recuperação
├── security/        # Validação de caminhos e permissões
├── tools/           # Ferramentas de leitura, escrita e execução
├── tests/           # Testes automatizados
├── workspace/       # Arquivos locais manipulados pelo agente (ignorado no Git)
├── main.py          # Interface de terminal
├── probe_tools.py   # Diagnóstico de chamadas de ferramentas
├── requirements.txt
└── README.md
```

---

## 🔒 Segurança e limitações

O MINI SKYNET utiliza validação de caminhos para operações de arquivo e exige confirmação antes de executar scripts Python. **Isso não equivale a uma sandbox de sistema operacional.**

- Scripts aprovados podem acessar arquivos, processos e rede com as permissões do usuário.
- A execução possui timeout de 30 segundos, mas processos filhos podem sobreviver ao encerramento do script principal.
- O agente não possui terminal arbitrário nem instalação automática de pacotes.
- A validação de sintaxe detecta erros de Python, **não** garante que a lógica esteja correta.
- O histórico não é persistido entre sessões; memória persistente ainda está no roadmap.
- Não coloque senhas, tokens ou dados sensíveis no workspace.

**Recomendação:** revise scripts antes de autorizar a execução e trabalhe em um ambiente isolado quando testar código desconhecido.

---

## 🔜 Próximos passos

- **v0.4.0 estável:** finalizar documentação, versionamento e publicação da versão validada.
- **v0.5.0:** adicionar memória persistente entre sessões.
- **v0.6.0:** melhorar o gerenciamento de projetos e tarefas.
- **v0.7.0:** integrar operações controladas com Git e terminal.
- **v1.0.0:** consolidar o agente local de programação.

---

## 👩🏻‍💻 Feito por

Desenvolvido com ❤️ por [Bruna Soncini](https://www.linkedin.com/in/brunasoncini/).
