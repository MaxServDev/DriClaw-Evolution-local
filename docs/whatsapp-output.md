# Handler de Saída: WhatsApp Output (v3.9) 📤🔊

O `WhatsAppOutputHandler` gerencia o envio de respostas da Dri para o WhatsApp através dos endpoints da **EvolutionAPI**.

## 🚀 Estratégias de Envio

### 1. Texto (Com Chunking Inteligente)
O WhatsApp possui um limite de ~4096 caracteres. O handler divide automaticamente mensagens longas:
- **Divisão por Parágrafo**: Tenta quebrar em `\n\n` ou `\n` para manter o fluxo de leitura.
- **Divisão por Palavra**: Se não houver quebras de linha, divide em espaços para não cortar palavras.
- **Frequência**: Respostas são enviadas sequencialmente em alta velocidade.

### 2. Áudio (Text-to-Speech) 🎙️
Se a flag `as_audio` estiver ativa (ex: quando o Max envia um áudio), a Dri responde por voz:
- **Motor OpenAI**: Usa o modelo `tts-1` com a voz `nova`.
- **Motor Edge-TTS (Fallback)**: Sintetiza áudio de alta qualidade sem custo via Microsoft Edge.
- **Formato**: Envia como "Nota de Voz" (PTT) nativa no WhatsApp.

### 3. Arquivos e Documentos 📄
A Dri pode enviar arquivos usando a tag de sistema `[SISTEMA_SEND_FILE:path]`:
- **Base64**: O arquivo é lido localmente, convertido para Base64 e enviado via endpoint `sendFile`.
- **Suporte**: Principalmente `.md`, `.txt` e PDFs gerados pela `file_generator`.

---

## 🛠️ Implementação Técnica (Python)

Utiliza a biblioteca `httpx` para chamadas assíncronas à EvolutionAPI.

### Endpoints Utilizados
- **Mensagem de Texto**: `/message/sendText/{instance}`
- **Nota de Voz**: `/message/sendWhatsAppAudio/{instance}`
- **Documentos**: `/message/sendMedia/{instance}` (com `mimetype` adequado).

### ⚙️ Gestão de Erros
- Em caso de falha de rede (ex: `10053`), o handler loga o erro mas não interrompe o loop da assistente, mantendo a resiliência.
- Mensagens de erro amigáveis são enviadas ao usuário se uma operação crítica falhar.

---

## 🧹 Ciclo de Vida
- O handler garante que buffers de áudio e arquivos temporários de resposta sejam excluídos após o envio bem-sucedido para economizar espaço no servidor.
