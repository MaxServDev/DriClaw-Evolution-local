# Spec: DriClaw — Módulo de Memória (SQLite) 🧠🗄️

Este documento detalha o sistema de persistência e gestão de contexto da Dri.

---

## 📓 1. Resumo
A Dri utiliza **SQLite** para manter a continuidade das conversas e gerenciar a janela de contexto das LLMs, garantindo que o Max nunca precise repetir informações já ditas.

---

## 🎯 2. Objetivos
- **G-01 (Persistência)**: Armazenar todas as mensagens (user, assistant, tool) para reconstrução de contexto em Python.
- **G-02 (Janela de Contexto)**: Truncar mensagens antigas automaticamente baseado no `MEMORY_WINDOW_SIZE` (configurável no `.env`), evitando estouro de tokens e custos excessivos.
- **G-03 (Cache de IDs)**: Mapear índices amigáveis (1, 2, 3) para IDs complexos de APIs (Gmail Message ID, Drive File ID), permitindo comandos como "baixe o arquivo 1".

---

## 🏗️ 3. Modelo de Dados (SQLite)

### Tabelas Principais:
1.  **`conversations`**: Agrupa mensagens por ID de conversa.
2.  **`messages`**: Armazena o conteúdo, papel (role) e timestamps.
3.  **`tool_cache`**: Mapeamento volátil de índices da conversa para IDs reais.
4.  **`scheduled_routines`**: Armazena as proatividades e alarmes do Max.

---

## 🛠️ 4. Implementação (`src/memory/`)
O acesso ao banco é assíncrono via biblioteca `aiosqlite`.
- **WAL Mode (Write-Ahead Logging)**: Ativado para permitir leituras concorrentes sem bloquear escritas durante o processamento de mensagens.
- **Repository Pattern**: Desacoplamento do SQL do motor de IA, facilitando manutenções e futuras migrações.

---

## 🛡️ 5. Segurança e Limpeza
- **Exclusão de Memória**: O comando `/reset` ou a flag `[SISTEMA_REQUISICAO_RESET]` acionam a limpeza de mensagens no banco para aquela conversa específica.
- **Privacidade**: O arquivo `driclaw.db` é local e não deve ser versionado no Git.
- **Sanitização**: Filtros aplicados na entrada para evitar Null Bytes ou caracteres que corrompam a query SQL.

---

## 🚀 6. Performance
A Dri prioriza a velocidade. Leituras de histórico para alimentar o System Prompt levam, em média, menos de 5ms, garantindo uma resposta fluida no WhatsApp.
