# Arquitetura de Skills (v4.0) — Cérebro vs Mãos 🧠🛠️

A Dri opera sob o paradigma de **Separação de Preocupações** entre Inteligência (Skills) e Execução (Tools).

## 🧩 O Conceito
1.  **Skills (Cérebro - Markdown)**: Localizadas em `.agents/skills/`. Definem a "vontade", o tom de voz e como usar os dados que as ferramentas retornam.
2.  **Tools (Mãos - Python)**: Localizadas em `src/tools/`. Scripts puros que executam comandos (CRUD, API, Download) e retornam apenas dados estruturados (JSON).

---

## 🏗️ Lista de Skills Ativas (15)

> Nota: a skill `canvas-design` foi descontinuada e removida do runtime.

| Skill | Descrição | Ferramentas Principais |
| :--- | :--- | :--- |
| **geral** | Padrão da Dri. Suporte proativo. | `web_search`, `gmail`, `drive`, `calendar` |
| **governanca** | Auditoria e conformidade de IA. | `script_executor`, `file_generator`, `search` |
| **operar-gmail** | Gestão profunda de e-mail. | `google_gmail` (list, read, send) |
| **gerenciar-drive** | Operações avançadas de arquivos. | `google_drive` (move, rename, upload) |
| **gerenciar-agenda** | Compromissos no Calendar. | `google_calendar` |
| **gerenciar-tarefas** | Listas de afazeres (Tasks). | `google_tasks` |
| **gerenciar-contatos** | Busca e CRUD de contatos. | `google_contacts` |
| **gerenciar-rotinas** | Alarmes e rotinas proativas. | `manage_routines` |
| **weather-forecast** | Previsão do tempo em tempo real. | `weather_lookup_tool` |
| **leitura-arquivos** | Extração de dados (PDF/XLSX/Word).| `web_reader` (local files) |
| **geracao-imagens** | Criação de artes visuais. | `vision_analysis` / `generate_image` |
| **gerador-arquivos** | Criação de documentos (.txt, .md). | `file_generator` |
| **noticias-e-tendencias**| Monitoramento de NewsData.io. | `news_search` |
| **legal-explainer** | Análise jurídica simplificada. | `web_reader` / `vision_analysis` |
| **skill-creator** | Fábrica de novas skills. | `script_executor`, `file_generator` |

---

## 🛠️ Princípios Arquiteturais

1.  **Independência de Camada**: Uma Tool não deve conhecer a personalidade da Dri. Uma Skill não deve conter lógica complexa de parse de bytes.
2.  **Filtragem Dinâmica**: O `AgentLoop` injeta apenas as ferramentas permitidas pela Skill no System Prompt do LLM.
3.  **Tags de Sistema**: As Mãos (Tools) sinalizam ações complexas via tags (ex: `[SISTEMA_SEND_FILE:path]`), que a interface interpreta no final do loop.
4.  **Injeção de Scripts**: Skills podem possuir subpastas de scripts Python para realizar tarefas de "pós-processamento" rápidas nos dados das ferramentas.

---

## 🔄 Fluxo de Execução
1. Input recebe mensagem.
2. Router seleciona a Skill mais próxima (ou usa `geral`).
3. AgentLoop carrega o `SKILL.md` + Ferramentas permitidas.
4. LLM executa ReAct (Thought/Action/Observation/Answer).
5. Output envia resposta e trata tags de sistema.
