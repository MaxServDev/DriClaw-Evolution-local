<h1 align="center">Dri ✨🐾</h1>

<p align="center">
  <b>A Assistente Pessoal Inteligente do Max — Powered by Antigravity</b>
</p>

---

A **Dri** é uma Agente de IA de alta performance, projetada para ser a parceira técnica definitiva do **Max** (Maximilian), Head de Inovação e Tecnologia. Integrada nativamente ao WhatsApp via EvolutionAPI, a Dri combina o raciocínio avançado do Gemini 2.0+ Pro/Flash com uma personalidade vibrante, metódica e levemente sarcástica.

Originalmente baseada no projeto *SadeClaw* do Prof.Sandeco, a versão atual (**v4.0 - Identity Edition**) foi profundamente refatorada para suportar múltiplos usuários (RBAC), isolamento de dados e novas ferramentas de consulta de inteligência corporativa.

## ✨ Superpoderes da Dri

- **🛠️ Arquitetura Brain vs Hands:** Tools puras em Python que retornam dados estruturados (JSON) e Skills em Markdown que orquestram a lógica, tom de voz e **entrega via tags de sistema**.
- **Portabilidade Total**: Uso obrigatório de `config.BASE_DIR` para resolução dinâmica de todos os caminhos do projeto.
- **Hot-Reload de Skills**: Altere qualquer `SKILL.md` ou script injetável e a Dri aprende na próxima mensagem.
- **Dri v3.9 (Resilience Edition)**: Autonomia total para ativar habilidades e suporte nativo a **Reações (Emoji)** e **Visão Computacional (GPT-4o)** no WhatsApp.
- **⏰ Rotinas Proativas Dinâmicas:** Agende lembretes, resumos e ações recorrentes via linguagem natural. A Dri verifica o banco de dados SQLite a cada ciclo e executa automaticamente.
- **🧩 Abilities & Script Injection:** Filtragem dinâmica de ferramentas por tarefa e injeção de scripts Python para automações complexas.
- **🧠 Agrupamento Inteligente:** Aguarda alguns segundos para consolidar mensagens e arquivos antes de responder (Debouncer).
- **👁️ Visão Computacional de Ponta:** Integrada via ferramenta especializada (`vision_analysis`) usando GPT-4o para análise textual rica de imagens.
- **🎯 Gerenciar Tarefas (Local):** Gestão de afazeres com sistema interno da Dri, sem necessidade de contas externas. Suporte a criar, listar, concluir e excluir via linguagem natural.- **🌤️ Previsão do Tempo (v1.0):** Consulta de clima em tempo real com dados de temperatura, umidade, precipitação, vento e previsão de 7 dias. Integrada com alarmes de rotina para monitoramento automático de chuva, frio e seco.- **🏢 Consulta de Empresas (CNPJ):** Skill dedicada à inteligência corporativa. Busca dados oficiais da Receita Federal (BrasilAPI), incluindo situação cadastral e quadro de sócios (QSA).
- **🚗 Consultora Automotiva (FIPE + Mercado):** Skill completa que busca o preço oficial (BrasilAPI/Fipe) e compara proativamente com a realidade de mercado em sites reais (Webmotors, OLX), com filtro regional por cidade/estado.
- **🕵️ Investigadora OSINT (Enriquecimento de Contatos):** Pesquisa em fontes abertas para localizar perfis profissionais, e-mails, LinkedIn e registros de conselhos (OAB, CRM, CREA).
- **📝 Geração de Documentos Word (.docx):** Criação profissional de documentos Word com sumário, cabeçalhos e formatação avançada.
- **📊 Geração de Apresentações (.pptx):** Montagem de slide decks e pitch decks automaticamente.
- **📇 Gerenciar Contatos (Google Contacts):** Busca, criação e organização de contatos por marcadores/etiquetas.
- **👥 Gerenciar Usuários (Admin):** Administração RBAC de acessos — adicionar, remover e gerenciar permissões.
- **🧬 Skill Creator (Admin):** Criação, edição, benchmarking e otimização de novas skills para a Dri.
- **🌐 Browser Headless (Playwright):** Navegação real em sites complexos (LinkedIn, Facebook, etc.) para OSINT e leitura onde scrapers simples falham.
- **🧩 Guia de Apoio ao Autismo:** Orientação sensível e estratégica para pais e cuidadores de crianças TEA, baseada em melhores práticas (ABA e sensorial).
- **� Carteira de Investimentos:** Gestão completa de portfólio — cadastro de ativos (ações, FIIs, ETFs, BDRs, renda fixa, cripto), registro de transações (compra/venda/dividendos/JCP), análise de posição com preço médio, rentabilidade vs CDI/IBOV, proventos acumulados e importação via imagem de extratos de corretora.
- **�🛡️ Isolamento de Identidade (RBAC):** Sistema avançado de permissões onde cada usuário tem sua própria memória, rotinas e acesso restrito a ferramentas.

- **�️ Roteamento Visual de Imagens:** Ao receber uma imagem, a Dri pré-analisa o conteúdo visual (GPT-4o-mini) para rotear automaticamente à skill correta — extrato de investimento vai para Carteira, boleto vai para Financeiro, contrato vai para Jurídico.
- **�📁 Google Drive Precision (v2.8):** Gestão de arquivos com **preservação de nome original**, comandos de **criar pastas**, **mover**, **renomear** e **smart download**.
- **🛡️ Auto-Resiliência:** Detecção e eliminação automática de processos fantasma na porta 3000 e **auto-retry** em falhas de conexão no Google Drive.
- **📊 Análise de Documentos (PDF/XLSX/Docx/CSV/TXT):** Skill dedicada para leitura e extração de dados com suporte a múltiplos formatos.
- **🗞️ Central de Notícias Brasileira:** Integração com **NewsData.io**.
- **🔍 Busca Web Geral & Reader:** Pesquisa profunda via **Tavily Pro**.
- **🎙️ Voz Profissional:** Transcrição Whisper-1 e respostas OpenAI TTS (Voz: Nova).
- **🛠️ Motor ReAct Autônomo:** Raciocínio lógico estruturado em Python.

## 📖 Como Usar a Dri

Para um guia completo de como interagir com a Dri, consulte o [USER_GUIDE.md](USER_GUIDE.md).

### Quick Start
- **Fale Naturalmente**: "Dri, quais são meus compromissos de amanhã?"
- **Use Comandos**: `/operar-gmail` para focar em e-mails.
- **Crie Rotinas**: "Dri, todos os dias às 08:00 me mande um resumo dos e-mails."
- **Gerencie Alarmes**: "Dri, quais rotinas eu tenho ativas?" / "Cancela o alarme 2."
- **Auditoria**: `/governanca Verifique a integridade do sistema`.
- **Imagens**: Mande um print de um erro e peça uma análise técnica.

## 🏗️ Arquitetura V3 (Evolution)

A Dri opera agora sob o princípio de **"Mãos Inteligentes"**:
1. **Tools (Hands)**: Executam tarefas de baixo nível (Python) e retornam apenas JSON.
2. **Skills (Brain)**: Contêm o "como fazer", o tom de voz e scripts injetados em Markdown.
3. **Agent Loop**: Orquestra a conversa em ciclos ReAct.

```mermaid
graph TB
    Max([👤 Max via WhatsApp])
    EvoAPI[☁️ EvolutionAPI]
    Dri[🏗️ Dri Engine - Python/FastAPI]
    LLM[🧠 Gemini 2.5 Flash / DeepSeek - Core IA]
    OpenAI[🎙️ OpenAI - Voz & Visão GPT-4o]
    Tavily[🌐 Tavily - Busca & Leitura]
    NewsData[🗞️ NewsData.io - Notícias BR]
    Google[☁️ Google Suite - Calendar/Tasks/Gmail/Drive/Contacts]
    Browser[🌐 Playwright - Headless Browser]
    BrasilAPI[🇧🇷 BrasilAPI - CNPJ/FIPE]

    Max <-->|Texto/Voz/Imagem/Email/Files| EvoAPI
    EvoAPI -->|Webhook| Dri
    Dri <-->|REST API| EvoAPI
    Dri <-->|Inferência Multi-Modo| LLM
    Dri <-->|Deep Search & Extract| Tavily
    Dri <-->|Brasil Real-Time News| NewsData
    Dri <-->|Workspace Integration| Google
    Dri <-->|STT/TTS/Vision| OpenAI
    Dri <-->|Web Scraping| Browser
    Dri <-->|Dados Oficiais BR| BrasilAPI
```

## 🚀 Setup e Instalação

### 1. Requisitos
- **Python 3.11+**
- **Evolution API** conectada (Baileys ou Cloud API).
- Chaves de API: **Gemini (Google)**, **OpenAI**, **Tavily** e **NewsData.io**.
- Túnel de rede (**Cloudflare Tunnel**) para recepção de webhooks.

### Nota Operacional: Versão do WhatsApp Web
- Em stacks com **Evolution API + Baileys**, evitar fixar uma versão antiga em
  `CONFIG_SESSION_PHONE_VERSION` quando houver falha de QR code, pareamento ou
  reconexão da instância.
- Em caso de dúvida, conferir a versão atual do WhatsApp Web em:
  https://wppconnect.io/pt-BR/whatsapp-versions/
- Procedimento recomendado:
  1. testar sem `CONFIG_SESSION_PHONE_VERSION`;
  2. recriar ou reconectar a instância;
  3. gerar novo QR code;
  4. reaplicar o webhook da instância.

### 2. Instalação Rápida (Windows)
```powershell
git clone https://github.com/MaxServDev/DriClaw.git
cd DriClaw
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Configuração (.env)
Copie o arquivo de exemplo e preencha com suas chaves:
```powershell
cp .env.example .env
```

> [!IMPORTANT]
> O arquivo [`.env.example`](.env.example) contém **todas as variáveis disponíveis** com descrição completa de cada uma. Ele é a fonte de verdade para configuração do projeto.

### Troubleshooting Rápido: Evolution + Baileys

### Evolution em Docker: callback para o host

Quando a Evolution API estiver rodando em container Docker e o webhook precisar
chamar a Dri no host Windows, nao use `localhost` na URL do webhook da
instancia. Do ponto de vista do container, use:

`http://host.docker.internal:3000/webhook/whatsapp`

Resumo pratico:
- `EVOLUTION_API_URL` no `.env` da Dri (host -> container): `http://127.0.0.1:8080`
- URL de webhook configurada dentro da Evolution (container -> host):
  `http://host.docker.internal:3000/webhook/whatsapp`

**Sintoma:** QR code não aparece, a instância fica `close`, ou o WhatsApp para de reconectar após atualização.

**Causa comum:** versão fixada e desatualizada do WhatsApp Web em `CONFIG_SESSION_PHONE_VERSION`.

**Verificação rápida:**
- conferir a versão atual em: https://wppconnect.io/pt-BR/whatsapp-versions/
- revisar se a stack da Evolution está usando uma imagem compatível e atual
- confirmar se a instância foi recriada ou reconectada após a mudança

**Ação recomendada:**
1. remover temporariamente `CONFIG_SESSION_PHONE_VERSION`;
2. manter `CONFIG_SESSION_PHONE_CLIENT` e `CONFIG_SESSION_PHONE_NAME`;
3. reiniciar a Evolution;
4. recriar ou reconectar a instância;
5. gerar novo QR code;
6. reaplicar o webhook da instância.

**Sinal de recuperação:**
- o QR volta a aparecer;
- a instância sai de `close`;
- a Dri volta a receber `messages.upsert` no webhook.


## 🗃️ Estrutura de Elite
- `main.py`: Entrypoint FastAPI.
- `src/core/`: Ciclo ReAct, Controller, Scheduler e Debouncer.
- `src/tools/`: "Hands" (Python JSON-only tools).
- `src/interface/`: Input/Output (WhatsApp via EvolutionAPI).
- `src/memory/`: Persistência SQLite.
- `.agents/skills/`: Definições das 23+ Skills ativas (Brain).
- `docs/`: Documentação técnica.
