# PRD (Product Requirements Document) — Dri Core (v3.9) 📋🐾✨

Este documento define os objetivos e requisitos funcionais da **Dri**, a assistente pessoal do Max.

---

## 🎯 1. Objetivos do Produto
Criar uma assistente de IA de alta performance, integrada ao WhatsApp, capaz de atuar como "Chief of Staff" técnico para o Max.

### Principais Pilares:
1.  **Onipresença**: Acesso total via WhatsApp (Texto, Áudio, Imagem).
2.  **Raciocínio Avançado**: Uso do motor ReAct (Python) para execução de tarefas complexas.
3.  **Ecossistema Google**: Integração nativa e bidirecional com Gmail, Calendar, Drive, Tasks e Contacts.
4.  **Proatividade**: Execução automática de rotinas e lembretes baseados em tempo.
5.  **Robustez**: Resiliência a falhas de rede e gestão inteligente de contexto (Brain vs Hands).

---

## 👥 2. Persona e Usuário
- **Usuário**: **Max** (Maximilian), Head de Inovação e Tecnologia. Ele é o único usuário autorizado (Whitelist).
- **Persona da Dri**: Vibrante, inteligente, metódica e leal. Usa emojis e gírias tech balanceadas.

---

## 🧩 3. Requisitos Funcionais

### 👁️ Multi-Modalidade
- [x] **Visão**: Analisar imagens via GPT-4o Vision para suporte técnico e descrições ricas.
- [x] **Voz**: Transcrever áudios (Whisper) e responder com voz humana (TTS OpenAI).

### 📧 Gestão de Workspace (Google)
- [x] **Gmail Smart Sync**: Listar apenas e-mails importantes (Aba Principal) e permitir leitura completa.
- [x] **Drive Precision**: CRUD de arquivos com preservação de nomes reais e download sob demanda.
- [x] **Agenda & Tasks**: Consultar e criar compromissos com reconhecimento de datas relativas.

### ⏰ Automação e Rotinas
- [x] **Agendamento Dinâmico**: O Max pode criar alarmes que disparam mensagens automáticas.
- [x] **Debouncing**: Agrupar mensagens para evitar respostas fragmentadas.

### 📊 Inteligência de Documentos
- [x] **Análise Técnica**: Ler e extrair dados de PDF, Excel, Word, CSV e Texto.

---

## 🛡️ 4. Segurança e Privacidade
- **Segredo de API**: Todas as comunicações com a EvolutionAPI devem ser autenticadas.
- **Whitelist**: O sistema deve ignorar qualquer número que não seja o do Max ou números autorizados no `.env`.
- **Memória Blindada**: O histórico de conversas é persistido em SQLite local, garantindo privacidade e velocidade.

---

## 🚀 5. Critérios de Sucesso
- A Dri deve responder em menos de 10 segundos para solicitações simples.
- A taxa de erro em operações de "Move/Rename" no Drive deve ser inferior a 5%.
- O Max deve se sentir "em parceria" com a assistente, e não apenas dando comandos a um bot.
