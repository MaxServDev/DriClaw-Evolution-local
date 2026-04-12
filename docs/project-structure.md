# Estrutura do Projeto DriClaw (v3.9) 📂🏗️

O DriClaw é um projeto em **Python 3.11+** que utiliza o framework **FastAPI** para gerenciar uma assistente de IA modular no WhatsApp.

## 🌳 Árvore de Diretórios

```text
DriClaw/
├── .agents/                 # Configurações da Persona e Skills (Antigravity)
│   ├── skills/              # Definições das 14 Skills (Brain)
│   └── workflows/           # Fluxos de trabalho automatizados
├── .antigravityrules/       # Regras globais de SDD e Codificação
├── docs/                    # Documentação Técnica e Especificações (SPECs)
├── src/                     # Código Fonte (Hands & Engine)
│   ├── core/                # Motor ReAct, AgentLoop, Scheduler e Controller
│   ├── interface/           # Handlers de Entrada/Saída (EvoAPI)
│   ├── memory/              # Camada de Dados (SQLite, Repositories)
│   ├── providers/           # Abstrações de LLM (Gemini, DeepSeek)
│   └── tools/               # Ferramentas Unitárias (Python JSON-only)
├── main.py                  # Entrypoint FastAPI & Lifespan
├── config.py                # Gestão de Variáveis de Ambiente e Paths
├── requirements.txt         # Dependências Python
└── .env (não versionado)    # Credenciais e Segredos
```

## 📜 Convenções
- **Linguagem**: Python 3.11+.
- **Case**: `snake_case` para arquivos, variáveis e funções; `PascalCase` para Classes.
- **Async**: Uso obrigatório de `async/await` para operações de I/O (Database, API, Webhook).
- **Paths**: Uso de `pathlib` e referência obrigatória ao `config.BASE_DIR`.

## 🧩 Módulos Principais

### 1. `src/core/`
- `agent_loop.py`: Implementação do ciclo Thought/Action/Observation/Answer.
- `agent_controller.py`: Orquestrador de alto nível (Router de Mensagens).
- `scheduler.py`: Gerenciador de rotinas proativas em tempo real.
- `debouncer.py`: Consolidador de mensagens fragmentadas do WhatsApp.

### 2. `src/interface/`
- `whatsapp_input.py`: Recebe webhooks da EvolutionAPI, valida segurança e extrai documentos/mídias.
- `whatsapp_output.py`: Envia mensagens, arquivos e áudios via EvolutionAPI com chunking inteligente.

### 3. `src/tools/`
- Ferramentas independentes que seguem a classe `BaseTool`.
- Exemplos: `google_drive.py`, `google_gmail.py`, `vision_analysis.py`, `tavily_search.py`.

### 4. `.agents/skills/`
- Cada subpasta contém um `SKILL.md` (instruções do "Cérebro").
- Define quais ferramentas são permitidas para aquela habilidade.
