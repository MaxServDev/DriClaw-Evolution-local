# Handler de Entrada: WhatsApp Input (v3.9) 📥🔍

O `WhatsAppInputHandler` é o responsável por receber, validar e processar todos os eventos vindos da **EvolutionAPI**.

## 🛡️ Segurança e Validação
Antes de qualquer processamento, o handler realiza as seguintes verificações:
1.  **Segredo do Webhook**: Valida se a `apikey` no header `value` corresponde ao `EVOLUTION_WEBHOOK_SECRET`.
2.  **Lista de Permissões**: Verifica se o `remoteJid` (número do remetente) está presente em `WHATSAPP_ALLOWED_NUMBERS`.
3.  **Filtro de Origem**: Ignora mensagens `fromMe=true` para evitar loops infinitos.
4.  **Agrupamento (Debouncing)**: Consolida mensagens enviadas sequencialmente em um curto intervalo de tempo.

---

## 🧩 Tipos de Mensagem Suportados

### 1. Texto e Reações
- Captura o conteúdo textual bruto.
- Processa **Reações** (Emojis), injetando o contexto emocional para a Dri entender que o Max reagiu a uma mensagem anterior.

### 2. Documentos e Tabelas 📄
Extrai o conteúdo textual de diversos formatos usando bibliotecas Python especializadas:
- **PDF**: Via `PyMuPDF (fitz)`.
- **Excel (.xlsx, .xls)**: Via `pandas`.
- **Word (.docx)**: Via `python-docx`.
- **CSV / TXT / MD**: Leitura de string pura.

### 3. Imagens (Visão GPT-4o) 👁️
- Converte imagens em Base64.
- Injeta os metadados da imagem no contexto do `AgentLoop`, permitindo que a ferramenta `vision_analysis` descreva o visual para a Dri.

### 4. Áudio (PTT / Audio Messages) 🎙️
- Downloads automáticos de arquivos de voz.
- Transcrição instantânea usando **OpenAI Whisper-1**.
- O texto transcrito é tratado como entrada principal e ativa a flag `as_audio` para que a DRI responda por voz se configurado.

---

## 🔄 Fluxo de Processamento Interno (Python)

```python
# Pseudo-fluxo simplificado
async def process(webhook_data):
    if not validate_secret(request): return Error(401)
    
    msg_type = detect_type(webhook_data)
    
    if msg_type == "text":
        content = webhook_data.text
    elif msg_type == "document":
        content = await extract_file_content(file_url)
    elif msg_type == "audio":
        content = await transcribe_with_whisper(audio_url)
    elif msg_type == "image":
        inject_image_to_context(image_b64)
        content = "O usuário enviou uma imagem. Use vision_analysis para analisar."

    return ParsedMessage(user_id, content, ...)
```

## 📂 Gestão de Temporários
Todos os arquivos baixados (mídias, áudios) são salvos no diretório configurado em `TMP_DIR` (geralmente `/tmp/`) e são acessíveis pelas ferramentas (`Tools`) durante o ciclo de execução.
