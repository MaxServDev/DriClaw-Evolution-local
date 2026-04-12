# Arquitetura DriClaw (WhatsApp Edition v3.9) 🏗️🐾✨

Este documento descreve a arquitetura técnica da **Dri**, uma assistente inteligente integrada ao WhatsApp, operando sob o padrão **Cérebro (Skills) vs Mãos (Tools)**.

---

## 🏗️ Visão Geral do Sistema

A Dri utiliza uma arquitetura **Event-Driven (Webhook)** baseada em **Python 3.11+** e **FastAPI**. O fluxo de dados é orquestrado entre a interface de mensagens (EvolutionAPI), o motor de raciocínio (Agent Loop) e as ferramentas de execução (Tools).

### 🔄 Fluxo de Mensagem
1.  **Entrada (Input)**: A EvolutionAPI dispara um webhook para a Dri.
2.  **Identificação**: O `AgentController` identifica o usuário (Max) e carrega o histórico de conversas do `SQLite`.
3.  **Raciocínio (Agent Loop)**: O LLM (Gemini/DeepSeek) decide quais ferramentas usar baseado na **Habilidade (Skill)** ativa.
4.  **Execução (Hands)**: As ferramentas em Python executam as tarefas e retornam dados estruturados.
5.  **Resposta (Output)**: A Dri formula a resposta final e envia arquivos ou áudios via EvolutionAPI.

---

## 🧩 Componentes Principais

### 1. Interface de Mensagens (`src/interface/`)
O módulo de interface é o ponto de contato com o mundo externo.
- **WhatsApp Input Handler**: Valida o segredo do webhook, filtra números permitidos e extrai mídias (PDF, Imagens, Áudio).
- **WhatsApp Output Handler**: Gerencia o envio de mensagens textuais (com quebra inteligente de 4096 caracteres), envio de arquivos (.md/.txt) e áudio (TTS via OpenAI/Edge-TTS).

### 2. Motor de Raciocínio (`src/core/`)
O "Coração" da assistente.
- **Agent Loop (ReAct)**: Ciclo infinito (até 5 iterações) de **Thought → Action → Observation → Answer**.
- **Agent Controller**: Roteador inteligente que decide qual Skill/Persona a Dri deve assumir.
- **Scheduler**: Monitor de rotinas SQLite que dispara tarefas temporais proativas.
- **Debouncer**: Consolidador de mensagens fragmentadas para evitar múltiplas respostas à mesma intenção.

### 3. Camada de Persistência (`src/memory/`)
A Dri possui memória de longo prazo usando **SQLite**.
- **Conversations/Messages**: Mantém o contexto de cada diálogo.
- **Tool Cache**: Traduz índices de conversas (ex: "Lê o e-mail 1") para IDs reais da API do Google.
- **Routines**: Armazena alarmes e proatividades do Max.

---

## 🎨 Multi-Modalidade e Inteligência

### 👁️ Visão Computacional (Vision)
Quando o Max envia uma imagem, ela é capturada pelo `whatsapp_input.py`, convertida para Base64 e injetada na ferramenta `vision_analysis`. A Dri (via GPT-4o) descreve a imagem para o Cérebro Principal (Gemini).

### 🎙️ Processamento de Áudio
- **Input**: Transcrita usando **OpenAI Whisper-1**.
- **Output**: Sintetizada via **OpenAI TTS (Voz: Nova)** ou **Edge-TTS**.

### 📁 Gestão Inteligente de Arquivos
Suporte nativo para leitura e processamento de:
- **Documentos**: PDF, Word (.docx), Markdown e Texto.
- **Dados**: Excel (.xlsx, .xls) e CSV.

---

## 🛡️ Segurança e Resiliência
- **Webhook Secret**: Cada requisição da EvolutionAPI deve conter o `apikey` configurado no `.env`.
- **Whitelist**: Somente o número do **Max** (definido em `WHATSAPP_ALLOWED_NUMBERS`) é autorizado a interagir.
- **Fallbacks**: Retentativa automática em falhas de conexão com o Google Drive e limpeza de arquivos temporários em `/tmp/`.

### 🔧 Compatibilidade do WhatsApp Web
- Quando a Dri usar **Evolution API via Baileys**, problemas de QR code,
	reconexão ou sessão `close` podem estar ligados a uma versão desatualizada do
	WhatsApp Web fixada em `CONFIG_SESSION_PHONE_VERSION`.
- Referência operacional para consultar a versão atual:
	https://wppconnect.io/pt-BR/whatsapp-versions/
- Regra prática:
	- manter `CONFIG_SESSION_PHONE_CLIENT` e `CONFIG_SESSION_PHONE_NAME`;
	- remover ou atualizar `CONFIG_SESSION_PHONE_VERSION` quando o QR deixar de
		ser gerado;
	- recriar a instância e gerar novo QR após a mudança.

---

## 🚀 Tecnologias Utilizadas
- **Linguagem**: Python 3.11+.
- **Backend**: FastAPI / Uvicorn.
- **Database**: SQLite (via `aiosqlite`).
- **AI Models**: Gemini 2.0+ (Core), GPT-4o (Vision), Whisper (STT), OpenAI TTS (Voz).
- **APIs**: EvolutionAPI v2 (WhatsApp), Google Workspace, Tavily, NewsData.io.
