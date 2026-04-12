# Especificação: Agent Loop ReAct (v1.0) 🧠⚙️

Este documento detalha o funcionamento interno do motor de raciocínio da Dri, implementado em **Python**.

---

## 🧠 1. O Modelo ReAct
A Dri utiliza o padrão **ReAct** (*Reasoning and Acting*) para resolver problemas complexos através de interações cíclicas com ferramentas.

### O Ciclo:
1.  **Thought**: O LLM gera um raciocínio interno sobre o pedido do usuário.
2.  **Action**: O LLM decide qual ferramenta chamar.
3.  **Action Input**: O LLM fornece os parâmetros necessários em formato JSON.
4.  **Observation**: O sistema executa a ferramenta em Python e retorna o resultado bruto (JSON) para o LLM.
5.  **Answer**: O LLM formula a resposta amigável final baseada nas observações.

---

## ⚙️ 2. Implementação Técnica (`src/core/agent_loop.py`)

### 🛑 Limites e Segurança
- **MAX_ITERATIONS**: O loop é limitado a **5 iterações** por padrão (`config.MAX_ITERATIONS`) para evitar loops infinitos e desperdício de tokens.
- **Registry Pattern**: Todas as ferramentas disponíveis são registradas no `ToolRegistry` e injetadas dinamicamente no System Prompt.

### 🛠️ Tool Execution
As ferramentas são classes Python que herdam de `BaseTool`. O loop injeta contextualmente os campos:
- `conversation_id`: Para persistência de memória e cache de IDs.
- `media_context`: Imagens Base64 para análise de visão se disponíveis.

### 🏷️ Tags de Sistema
O sistema observa a saída das ferramentas em busca de tags especiais:
- `[SISTEMA_SEND_FILE:path]`: Sinaliza que o handler de saída deve converter o arquivo local em Base64 e enviar via WhatsApp.
- `[SISTEMA_REQUISICAO_RESET]`: Sinaliza que a memória da conversa deve ser limpa após a resposta.

---

## 🔄 3. Gestão de Fluxo

### Injeção de Skills
O `AgentLoop` recebe instruções extras de acordo com a habilidade ativa:
- **Exemplo**: `/operar-gmail` injeta instruções específicas sobre como formatar links de e-mail e ignorar abas de promoção.

### Debouncing (Consolidação)
O `AgentLoop` só é disparado quando o `Debouncer` sinaliza que o usuário terminou de enviar o bloco de mensagens/arquivos, garantindo que a Dri tenha todo o contexto visual e textual antes de começar a pensar.

---

## 🧪 4. Exemplo de Raciocínio
```text
Thought: O Max quer saber meus compromissos de amanhã. Vou usar o Calendar.
Action: google_calendar
Action Input: {"action": "list", "time_min": "2026-03-19T00:00:00Z", "time_max": "2026-03-19T23:59:59Z"}
Observation: [{"id": "abc1", "summary": "Reunião de Inovação", "start": "10:00"}]
Thought: Encontrei uma reunião. Vou formatar a resposta amigável.
Answer: Oi Max! ✨ Amanhã você tem uma "Reunião de Inovação" às 10:00. Quer que eu prepare algum resumo antes? 🐾🚀
```
