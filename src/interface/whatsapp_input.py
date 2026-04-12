"""
src/interface/whatsapp_input.py — DriClaw
Handler de entrada: recebe webhooks da EvolutionAPI, valida segurança,
extrai texto de mensagens (texto, PTT/áudio, PDF, .md) e retorna ParsedMessage.
"""
import base64
import collections
import logging
import os
import re
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

import config

from .evolution_client import EvolutionApiClient

logger = logging.getLogger(__name__)


@dataclass
class ParsedMessage:
    """Mensagem já validada e processada, pronta para o AgentController."""
    user_id: str           # Número normalizado (parte antes do @)
    remote_jid: str        # JID completo para envio (@s.whatsapp.net ou @lid)
    text: str              # Texto extraído (de texto, PDF, .md ou transcrição Whisper)
    respond_as_audio: bool = False  # True quando entrada foi PTT -> responder com áudio
    image_b64: str | None = None    # Dados da imagem em Base64 (para Visão)
    image_mimetype: str | None = None # Tipo da imagem (ex: image/jpeg)

    def __post_init__(self):
        # Corrige erro de mojibake (double UTF-8 encoding) provindo do Webhook
        if self.text and isinstance(self.text, str):
            try:
                self.text = self.text.encode("latin-1").decode("utf-8")
            except (UnicodeEncodeError, UnicodeDecodeError):
                pass




class WhatsAppInputHandler:
    """Valida e processa eventos MESSAGES_UPSERT da EvolutionAPI."""

    def __init__(self, client: EvolutionApiClient) -> None:
        self._client = client
        self._processed_msg_ids = collections.OrderedDict()

    @staticmethod
    def _extract_instance_name(payload: dict[str, Any]) -> str:
        """Extrai o nome da instância da Evolution a partir do webhook."""
        data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
        sender = data.get("sender") if isinstance(data.get("sender"), dict) else {}

        candidates = [
            payload.get("instance"),
            payload.get("instanceName"),
            payload.get("instance_name"),
            data.get("instance"),
            data.get("instanceName"),
            data.get("instance_name"),
            sender.get("instance"),
            sender.get("instanceName"),
        ]

        for candidate in candidates:
            if isinstance(candidate, str) and candidate.strip():
                return candidate.strip()
        return ""

    @staticmethod
    def _normalize_phone(raw: Any) -> str:
        """Normaliza um telefone removendo caracteres não numéricos."""
        if raw is None:
            return ""
        text = str(raw).strip()
        if not text:
            return ""
        if "@" in text:
            text = text.split("@", 1)[0]
        digits = re.sub(r"\D", "", text)
        return digits

    def _extract_phone_from_payload(
        self,
        data: dict[str, Any],
        key: dict[str, Any],
    ) -> str:
        """Extrai número de telefone explícito do payload da Evolution.

        Prioriza campos numéricos novos da Evolution para evitar depender de
        LID mapping (DE/PARA). Mantém fallback para estruturas antigas.
        """
        sender = data.get("sender") if isinstance(data.get("sender"), dict) else {}

        candidates = [
            sender.get("phone"),
            sender.get("phoneNumber"),
            sender.get("number"),
            sender.get("id"),
            sender.get("jid"),
            sender.get("remoteJid"),
            data.get("participant"),
            data.get("senderJid"),
            data.get("senderPn"),
            key.get("participant"),
            key.get("participantPn"),
        ]

        for candidate in candidates:
            phone = self._normalize_phone(candidate)
            if len(phone) >= 10:
                return phone

        return ""

    async def process(self, apikey: str, payload: dict[str, Any]) -> ParsedMessage | None:
        """Valida e extrai a mensagem. Retorna None para descartar silenciosamente.

        Guards obrigatórios (em ordem):
          1. Secret do webhook (apikey header)
          2. Evento válido (MESSAGES_UPSERT)
          3. Não é eco próprio (fromMe=False)
          4. Número na whitelist
          5. Payload bem formado (tem data.message)
        """
        logger.info(f"[Input] Webhook recebido: event={payload.get('event')}")

        webhook_instance = self._extract_instance_name(payload)
        if webhook_instance:
            logger.info(
                "[Input] Instância detectada no webhook: %s",
                webhook_instance,
            )
            self._client.set_instance(webhook_instance)

        # ── Guard 1: Validar secret ──────────────────────────────────────────
        # Se o header for enviado, deve bater com o secret configurado.
        # Se não for enviado (EvolutionAPI sem suporte a headers customizados),
        # loga aviso e continua — segurança garantida pela whitelist de números.
        if apikey:
            if apikey != config.EVOLUTION_WEBHOOK_SECRET:
                logger.warning("[Input] BLOQUEADO: secret inválido.")
                return None
        else:
            logger.warning("[Input] Header 'apikey' ausente — validando apenas pela whitelist.")

        # ── Guard 2: Evento correto (v2: 'messages.upsert' | v1: 'MESSAGES_UPSERT') ──
        event = payload.get("event", "").lower().replace("_", ".")
        if event != "messages.upsert":
            logger.debug(f"[Input] Evento ignorado: '{payload.get('event')}'")
            return None


        data = payload.get("data", {})
        key = data.get("key", {})
        msg_id = key.get("id", "")

        # ── Guard 2.5: Deduplicação de Webhooks ──────────────────────────────
        if msg_id:
            if msg_id in self._processed_msg_ids:
                logger.debug(f"[Input] Mensagem duplicada ignorada (id={msg_id[:10]}...).")
                return None
            self._processed_msg_ids[msg_id] = True
            if len(self._processed_msg_ids) > 1000:
                self._processed_msg_ids.popitem(last=False)

        # ── Guard 3: Eco próprio ─────────────────────────────────────────────
        if key.get("fromMe", False):
            logger.debug("[Input] Eco próprio detectado — descartado.")
            return None

        remote_jid: str = key.get("remoteJid", "")
        raw_remote_jid = remote_jid

        # ── Guard 4: Apenas mensagens diretas (DM) ──────────────────────────
        if "@g.us" in remote_jid:
            logger.debug("[Input] Mensagem de grupo — descartada.")
            return None

        # ── Extrair user_id ──────────────────────────────────────────────────
        # EvolutionAPI v2: remoteJid pode ser @s.whatsapp.net ou @lid (LID).
        # Para DMs, a EvolutionAPI pode mandar o JID real ou o LID do usuário.
        # Nós processamos e armazenamos o ID real extraído sem o domínio.

        user_id = remote_jid.split("@")[0].strip()

        # Evolution nova: quando vier número explícito no payload, usamos esse
        # valor e evitamos qualquer dependência de DE/PARA para identificar user.
        payload_phone = self._extract_phone_from_payload(data, key)
        if payload_phone:
            user_id = payload_phone
            remote_jid = f"{payload_phone}@s.whatsapp.net"
            logger.info(
                "[Input] Número explícito no payload detectado: %s",
                payload_phone,
            )

        # Fallback legado: suporte a LID mapping + resolução dinâmica.
        elif user_id in config.WHATSAPP_LID_MAPPING:
            real_num = config.WHATSAPP_LID_MAPPING[user_id]
            logger.info(f"[Input] Mapeamento: {user_id} -> {real_num}")
            user_id = real_num
            remote_jid = f"{real_num}@s.whatsapp.net"
        elif "@lid" in remote_jid:
            resolved = await self._client.resolve_number(remote_jid)
            if resolved != remote_jid and "@" not in resolved:
                user_id = resolved
                remote_jid = f"{resolved}@s.whatsapp.net"
            else:
                logger.warning(f"[Input] LID {user_id} nao resolvido dinamicamente.")

        logger.info(f"[Input] Mensagem de: {user_id} (jid={remote_jid})")

        # ── Guard 5: Verificação de Usuário no Banco de Dados ────────────────
        from src.memory.user_repo import UserRepository
        repo = UserRepository()
        user_info = await repo.get_user(user_id)
        raw_lid = raw_remote_jid.split("@", 1)[0] if raw_remote_jid.endswith("@lid") else None

        async def _sync_lid_if_needed() -> None:
            """Sincroniza whatsapp_lid automaticamente quando vier no webhook."""
            if not raw_lid or not user_info:
                return

            current_lid = user_info.get("whatsapp_lid")
            if current_lid == raw_lid:
                return

            ok = await repo.create_user(
                phone_number=user_id,
                name=user_info.get("name") or f"Convidado {user_id[-4:]}",
                is_admin=bool(user_info.get("is_admin")),
                is_active=bool(user_info.get("is_active")),
                whatsapp_lid=raw_lid,
            )
            if ok:
                logger.info("[Input] LID sincronizado automaticamente para %s", user_id)
            else:
                logger.warning("[Input] Falha ao sincronizar LID para %s", user_id)

        if not user_info:
            # Bootstrap: Se o usuário está no .env antigo, converte-o para Admin no DB.
            if user_id in config.WHATSAPP_ALLOWED_NUMBERS:
                logger.info(f"[Input] Fazendo bootstrap do admin {user_id} para o banco de dados.")
                await repo.create_user(user_id, name="Admin", is_admin=True, is_active=True)
                user_info = await repo.get_user(user_id)
                await _sync_lid_if_needed()
            else:
                logger.warning(
                    "[Input] Usuário desconhecido detectado: %s. "
                    "Criando pendente e aguardando aprovação do admin.",
                    user_id,
                )

                # Cria usuário pendente/inativo para fluxo de aprovação.
                pending_name = f"Convidado {user_id[-4:]}"
                await repo.create_user(
                    phone_number=user_id,
                    name=pending_name,
                    is_admin=False,
                    is_active=False,
                    whatsapp_lid=raw_lid,
                )

                # Tenta extrair texto para dar contexto ao Admin
                message_obj = data.get("message", {})
                sample_text = (
                    message_obj.get("conversation")
                    or message_obj.get("extendedTextMessage", {}).get("text", "[Mídia/Outro]")
                )

                # Identificar um Admin válido (preferencialmente um número de telefone real)
                admin_number = None
                for candidate in config.WHATSAPP_ALLOWED_NUMBERS:
                    # Resolve se for um LID mapeado
                    resolved = config.WHATSAPP_LID_MAPPING.get(candidate, candidate)
                    if resolved and not resolved.endswith("@lid") and len(resolved) > 8:
                        admin_number = resolved
                        break

                if admin_number:
                    # Garantir que o admin_number seja um JID completo para envio
                    admin_jid = admin_number if "@" in admin_number else f"{admin_number}@s.whatsapp.net"

                    # Exibe referência amigável para aprovação manual
                    display_id = f"{raw_lid}@lid" if raw_lid else user_id
                    alert = (
                        f"🔔 *Novo contato aguardando aprovação*\n"
                        f"📱 *Número:* {user_id}\n"
                        f"🆔 *Origem:* `{display_id}`\n"
                        f"📝 *Mensagem:* \"{sample_text}\"\n\n"
                        f"Para aprovar acesso: \n"
                        f"*Dri, altere o status do usuário {user_id} para ativo*\n"
                        f"Para manter bloqueado, não faça nada."
                    )
                    await self._client.send_text(admin_jid, alert)

                # Desconhecido sempre bloqueado até aprovação explícita.
                return None
        else:
            await _sync_lid_if_needed()
            if not user_info.get("is_active", 0):
                logger.warning(f"[Input] WARN: usuário inativo no banco de dados — descartado: {user_id}")
                return None

        # ── MARCA COMO LIDA ────────────────────────────────────────────────────
        # Marcar a mensagem como lida no WhatsApp assim que passar nas validações
        # mark_message_read() chama resolve_number() automaticamente (resolve LID se necessário)
        if msg_id and remote_jid:
            try:
                await self._client.mark_message_read(remote_jid, msg_id)
            except Exception as exc:
                logger.warning(f"[Input] Falha ao marcar mensagem como lida: {exc}")

        logger.info(f"[Input] Mensagem validada e marcada como lida: {msg_id[:10]}...")
        message_obj = data.get("message", {})
        if not message_obj:
            logger.debug("[Input] Payload sem 'message' â€” descartado.")
            return None

        return await self._extract(user_id, remote_jid, message_obj, data)

    async def _extract(
        self, user_id: str, remote_jid: str, message_obj: dict, data: dict
    ) -> ParsedMessage | None:
        """Identifica o tipo e extrai o conteúdo de texto priorizando Mídias."""

        # 1. Documento (PDF, .md, .docx, .csv) ou Imagem como Documento -> Alta prioridade
        doc_msg = message_obj.get("documentMessage") or message_obj.get("documentWithCaptionMessage", {}).get("message", {}).get("documentMessage")
        if doc_msg:
            # Tenta extrair o nome do arquivo de várias possíveis chaves
            filename = doc_msg.get("fileName") or doc_msg.get("filename") or doc_msg.get("title") or ""
            logger.info(f"[Input] Documento detectado de {user_id}. Nome extraído: '{filename}'. Chaves: {list(doc_msg.keys())}")
            caption = doc_msg.get("caption", "") or message_obj.get("documentWithCaptionMessage", {}).get("caption", "")
            mimetype = doc_msg.get("mimetype", "")

            # Se for uma imagem disfarçada de documento (ex: para não perder qualidade)
            if mimetype.startswith("image/"):
                logger.info(f"[Input] Documento é na verdade uma imagem ({mimetype}). Roteando para Visão.")
                return await self._process_image(user_id, remote_jid, message_obj, doc_msg, data, filename=filename)

            # Extrai o texto gigante do documento - Passamos o message_obj original para manter o contexto do Download
            doc_text = await self._extract_document(message_obj, filename, caption, data)

            if not doc_text:
                final_content = f"⚠️ [SISTEMA] Não consegui extrair o conteúdo do arquivo '{filename}'. Verifique se ele não está corrompido ou vazio."
            else:
                final_content = doc_text
                # Agrega a legenda contextual (o pedido do usuário ex: 'Me resuma isso') com o doc_text
                if caption and caption not in final_content:
                    final_content = f"[{caption}]\n\n{doc_text}"

            logger.info(f"[Input] Documento '{filename}' processado ({len(final_content)} chars).")
            # Informa o Agente sobre o nome do arquivo para facilitar upload posterior
            final_content += f"\n\n[SISTEMA: Arquivo '{filename}' salvo em tmp/ para possível upload ao Drive]"
            return ParsedMessage(user_id=user_id, remote_jid=remote_jid, text=final_content)

        # 2. Imagem (Foto com ou sem legenda) -> NOVO Fase 6
        img_msg = message_obj.get("imageMessage")
        if img_msg:
            # Tenta pegar filename mesmo em ImageMessage (algumas APIs enviam se for anexo)
            filename = img_msg.get("fileName") or img_msg.get("filename") or ""
            return await self._process_image(user_id, remote_jid, message_obj, img_msg, data, filename=filename)

        # 4. Vídeo
        video_msg = message_obj.get("videoMessage")
        if video_msg:
            caption = video_msg.get("caption", "")
            mimetype = video_msg.get("mimetype", "video/mp4")
            nota = f" [SISTEMA: O usuário enviou um VÍDEO ({mimetype}). "
            if caption: nota += f"Legenda: '{caption}'. "
            nota += "No momento não consigo processar vídeos. Avise-o que recebeu, mas não pode 'vê-lo' ainda.]"
            return ParsedMessage(user_id=user_id, remote_jid=remote_jid, text=nota)

        # 5. Sticker / Figurinha
        if "stickerMessage" in message_obj:
            return ParsedMessage(user_id=user_id, remote_jid=remote_jid, text=" [SISTEMA: O usuário enviou uma Figurinha/Sticker. Apenas ignore ou comente que recebeu um sticker legal.]")

        # 5.1 Reaction / Reação -> NOVO
        reaction_msg = message_obj.get("reactionMessage")
        if reaction_msg:
            emoji = reaction_msg.get("text", "")
            logger.info(f"[Input] Reação detectada de {user_id}: {emoji}")
            return ParsedMessage(
                user_id=user_id,
                remote_jid=remote_jid,
                text=f" [SISTEMA: O usuário REAGIU à sua mensagem anterior com o emoji {emoji}. Isso é um sinal de feedback ou emoção. Apenas continue a conversa naturalmente ou agradeça o carinho se for um coração/curtida.]"
            )

        # 6. PTT / áudio -> Transcrever com Whisper
        if "pttMessage" in message_obj or "audioMessage" in message_obj:
            text = await self._transcribe_audio(message_obj, data)
            if text:
                return ParsedMessage(user_id=user_id, remote_jid=remote_jid, text=text, respond_as_audio=False)
            return None

        # 7. Texto simples -> Fallback/Baixa prioridade
        if text := (
            message_obj.get("conversation")
            or message_obj.get("extendedTextMessage", {}).get("text")
        ):
            return ParsedMessage(user_id=user_id, remote_jid=remote_jid, text=text)

        # 8. Outros (Localização, Contato, etc)
        outros = list(message_obj.keys())
        logger.info(f"[Input] Tipo de mensagem não processado diretamente: {outros}")
        return ParsedMessage(
            user_id=user_id,
            remote_jid=remote_jid,
            text=f" [SISTEMA: O usuário enviou um conteúdo do tipo {outros}. No momento você não consegue processar esse tipo de dado. Informe-o gentilmente.]"
        )

    async def _transcribe_audio(self, message_obj: dict, data: dict) -> str:
        """Baixa áudio PTT e transcreve com a API OpenAI (Whisper remoto)."""
        tmp_path: str | None = None
        try:
            from openai import AsyncOpenAI

            b64 = await self._get_base64(message_obj, data)
            if not b64:
                return ""

            audio_bytes = base64.b64decode(b64)
            with tempfile.NamedTemporaryFile(
                suffix=".ogg", dir=config.TMP_DIR, delete=False
            ) as tmp:
                tmp_path = tmp.name
                tmp.write(audio_bytes)

            if not config.OPENAI_API_KEY:
                logger.warning("[Input] OPENAI_API_KEY não configurada. Áudio ignorado.")
                return "⚠️ Chave da OpenAI não configurada. Não posso ouvir áudios no momento."

            client = AsyncOpenAI(api_key=config.OPENAI_API_KEY)

            logger.info("[Whisper] Enviando áudio PTT para OpenAI API...")
            with open(tmp_path, "rb") as audio_file:
                transcription = await client.audio.transcriptions.create(
                    model="whisper-1",
                    file=audio_file,
                    language="pt"
                )

            logger.info(f"[Input] Transcrição concluída: '{transcription.text[:60]}...'")
            return transcription.text

        except Exception as exc:
            logger.error(f"[Input] Erro na transcrição via OpenAI: {exc}")
            return "⚠️ Erro interno ao transcrever este áudio pela OpenAI."
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass



    async def _extract_document(
        self, message_obj: dict, filename: str, caption: str, data: dict
    ) -> str:
        """Extrai texto de PDF, DOCX, MD, CSV ou TXT."""
        tmp_path: str | None = None
        try:
            b64 = await self._get_base64(message_obj, data)
            if not b64:
                logger.warning(f"[Input] Falha ao obter Base64 para o arquivo {filename}")
                return caption or ""

            file_bytes = base64.b64decode(b64)
            logger.info(f"[Input] Arquivo '{filename}' baixado. Tamanho: {len(file_bytes)} bytes.")

            # File Size Guard: 5MB (5 * 1024 * 1024 bytes) = 5242880 bytes
            if len(file_bytes) > 5242880:
                logger.warning(f"[Input] ARQUIVO REJEITADO: {filename} excede 5MB. ({len(file_bytes)} bytes)")
                return f"⚠️ [SISTEMA] O arquivo '{filename}' excedeu o limite máximo seguro de leitura (5MB). Resuma-o ou separe em partes menores."

            # Roteamento seguro de extensão
            ext = os.path.splitext(filename.lower())[1]
            allowed_exts = {".pdf", ".md", ".txt", ".csv", ".docx", ".xlsx", ".xls"}

            # Tratativa especial para .doc (Word 97-2003) - python-docx não lê binário puro
            if ext == ".doc":
                logger.warning(f"[Input] Arquivo .doc (legado) detectado: {filename}")
                return f"⚠️ [SISTEMA] O arquivo '{filename}' está no formato .doc (antigo). Para que eu consiga ler o conteúdo, por favor, salve-o como .docx ou exporte para PDF e envie novamente. ✨"

            if ext not in allowed_exts:
                logger.warning(f"[Input] Extensão de documento não suportada: {ext}")
                return f"⚠️ [SISTEMA] Eu ainda não consigo ler arquivos '{ext}'. Por favor, envie em PDF, DOCX, CSV ou TXT."

            # Percistência em TMP_DIR para permitir upload posterior (Brain vs Hands)
            target_path = os.path.join(config.TMP_DIR, filename)
            with open(target_path, "wb") as f:
                f.write(file_bytes)

            tmp_path = target_path # Para uso nas funções de extração abaixo

            if ext == ".pdf":
                extracted = self._extract_pdf(tmp_path)
            elif ext == ".docx":
                extracted = self._extract_docx(tmp_path)
            elif ext in {".xlsx", ".xls"}:
                extracted = self._extract_excel(tmp_path)
            else:
                # md, txt, csv - São textos planos decodificáveis UTF-8
                extracted = Path(tmp_path).read_text(encoding="utf-8", errors="replace")

            logger.info(f"[Input] Extração concluída para '{filename}': {len(extracted)} caracteres. Arquivo mantido em tmp/ para possível upload.")

            # TOKEN GUARD: O Gemini/OpenAI tem limites de tokens por minuto (TPM).
            # Para contas GPT-4o com limite de 30k TPM (caso do Max),
            # reduzimos o teto para 40k caracteres (~10k-12k tokens) para deixar margem de manobra.
            MAX_CHARS = 40000
            if len(extracted) > MAX_CHARS:
                logger.warning(f"[Input] Poda de Segurança: Documento {filename} reduzido de {len(extracted)} para {MAX_CHARS} chars.")
                extracted = (
                    f"{extracted[:MAX_CHARS]}\n\n"
                    f"⚠️ [SISTEMA: CONTEÚDO TRUNCADO PARA EVITAR ERRO DE COTA (429) - TOTAL ORIGINAL: {len(extracted)} caracteres]"
                )

            if not extracted:
                return f"⚠️ [SISTEMA] O conteúdo extraído de '{filename}' está vazio ou não pôde ser interpretado."

            return extracted

        except Exception as exc:
            logger.error(f"[Input] Erro ao processar documento: {exc}")
            return caption or "⚠️ Erro interno ao ler o conteúdo deste documento."
        # REMOVIDO: finally cleanup. Mantemos o arquivo em tmp/ para permitir upload ao Drive se solicitado.



    def _extract_docx(self, path: str) -> str:
        """Extrai texto de DOCX via python-docx."""
        try:
            import docx
            doc = docx.Document(path)
            return "\n".join(paragraph.text for paragraph in doc.paragraphs if paragraph.text.strip())
        except ImportError:
            logger.warning("[Input] python-docx não disponível — DOCX ignorado.")
            return ""
        except Exception as exc:
            logger.error(f"[Input] Falha ao processar formatação do DOCX: {exc}")
            return ""

    def _extract_excel(self, path: str) -> str:
        """Extrai dados de planilhas Excel (.xlsx, .xls) via pandas com limite de segurança."""
        try:
            import pandas as pd
            # Lê todas as abas da planilha
            excel_data = pd.read_excel(path, sheet_name=None)
            full_text = []

            for sheet_name, df in excel_data.items():
                full_text.append(f"--- ABA: {sheet_name} ---")
                if df.empty:
                    full_text.append("[Aba vazia]")
                else:
                    # Otimização: Se a aba for gigante (> 100 linhas), pegamos apenas uma amostra
                    # para evitar estourar o limite de tokens da OpenAI
                    MAX_ROWS_PER_SHEET = 100
                    if len(df) > MAX_ROWS_PER_SHEET:
                        logger.warning(f"[Input] Aba '{sheet_name}' muito grande ({len(df)} rows). Truncando para {MAX_ROWS_PER_SHEET}.")
                        df_sample = df.head(MAX_ROWS_PER_SHEET)
                        full_text.append(df_sample.to_string(index=False))
                        full_text.append(f"\n[Aba '{sheet_name}' truncada em {MAX_ROWS_PER_SHEET} linhas de um total de {len(df)}]")
                    else:
                        full_text.append(df.to_string(index=False))
                full_text.append("\n")

            return "\n".join(full_text)
        except ImportError:
            logger.warning("[Input] pandas ou openpyxl não disponíveis — Excel ignorado.")
            return "⚠️ [SISTEMA] O servidor não possui as bibliotecas necessárias para ler Excel (pandas/openpyxl)."
        except Exception as exc:
            logger.error(f"[Input] Falha ao processar planilha Excel: {exc}")
            return f"⚠️ [SISTEMA] Falha ao processar planilha Excel: {str(exc)}"

    def _extract_pdf(self, path: str) -> str:
        """Extrai texto de PDF via PyMuPDF."""
        try:
            import fitz  # PyMuPDF
            doc = fitz.open(path)
            return "\n".join(page.get_text() for page in doc).strip()
        except ImportError:
            logger.warning("[Input] PyMuPDF não disponível — PDF ignorado.")
            return ""

    async def _process_image(
        self, user_id: str, remote_jid: str, message_obj: dict, img_msg: dict, data: dict, filename: Optional[str] = None
    ) -> ParsedMessage | None:
        """Processa uma mensagem de imagem, extraindo o base64 para Visão."""
        try:
            caption = img_msg.get("caption", "")
            mimetype = img_msg.get("mimetype", "image/jpeg")

            # Controle de Formato
            allowed_formats = {"image/jpeg", "image/png", "image/webp"}
            if mimetype not in allowed_formats:
                logger.warning(f"[Input] Formato de imagem não suportado: {mimetype}")
                return ParsedMessage(
                    user_id=user_id,
                    remote_jid=remote_jid,
                    text=f"⚠️ [SISTEMA] O formato de imagem '{mimetype}' ainda não é suportado. Por favor, envie em JPG, PNG ou WEBP. ✨"
                )

            logger.info(f"[Input] Baixando imagem de {user_id}. Mimetype: {mimetype}")

            # Download e extração do Base64
            # IMPORTANTE: Passar o message_obj completo para que _get_base64 encontre a chave imageMessage
            b64 = await self._get_base64(message_obj, data)
            if not b64:
                logger.error(f"[Input] Falha ao obter Base64 da imagem de {user_id}")
                logger.debug(f"[Input] message_obj estrutura: {list(message_obj.keys())}")
                logger.debug(f"[Input] img_msg estrutura: {list(img_msg.keys())}")
                logger.debug(f"[Input] data estrutura: {list(data.keys())}")
                # Tenta uma segunda abordagem: buscar diretamente em img_msg
                b64 = img_msg.get("base64", "")
                if not b64:
                    return ParsedMessage(
                        user_id=user_id,
                        remote_jid=remote_jid,
                        text="⚠️ [SISTEMA] EvolutionAPI não enviou o base64 da imagem. Verificando logs... Tente reenviar. ✨"
                    )

            # Persistência em TMP_DIR para permitir upload posterior (Brain vs Hands)
            try:
                img_bytes = base64.b64decode(b64)
                timestamp = int(time.time())

                if filename:
                    # Usa o nome original se disponível (caso de DocumentMessage)
                    img_filename = filename
                else:
                    # Fallback para fotos normais
                    ext_map = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
                    img_ext = ext_map.get(mimetype, ".jpg")
                    img_filename = f"user_img_{timestamp}{img_ext}"

                target_path = os.path.join(config.TMP_DIR, img_filename)

                with open(target_path, "wb") as f:
                    f.write(img_bytes)
                logger.info(f"[Input] Imagem salva em tmp/ para possível upload: {img_filename}")
                save_status = f"\n[SISTEMA: Imagem salva localmente como '{img_filename}']"
            except Exception as e:
                logger.error(f"[Input] Erro ao salvar imagem localmente: {e}")
                save_status = ""

            # Nota de consciência para a IA
            if filename:
                save_status = f"\n[SISTEMA: Imagem salva localmente como '{img_filename}'. ESTE É O NOME REAL DO ARQUIVO. USE-O OBRIGATORIAMENTE NO PARÂMETRO 'name' AO FAZER O UPLOAD.]"
            else:
                save_status = f"\n[SISTEMA: Imagem salva localmente como '{img_filename}']"

            system_note = f"[SISTEMA: O usuário enviou uma imagem. Analise-a junto com o texto/legenda abaixo. {save_status}]"
            text_with_note = f"{system_note}\n\n{caption}" if caption else system_note

            return ParsedMessage(
                user_id=user_id,
                remote_jid=remote_jid,
                text=text_with_note,
                image_b64=b64,
                image_mimetype=mimetype
            )
        except Exception as exc:
            logger.error(f"[Input] Erro ao processar imagem: {exc}", exc_info=True)
            return None

    async def _get_base64(self, message_obj: dict, data: dict) -> str:
        """Obtém base64 do payload ou consulta a EvolutionAPI."""
        # Protege contra tipos errados
        if not isinstance(message_obj, dict):
            return ""

        # Se 'base64' já estiver no objeto (caso comum em webhooks bem alimentados)
        if message_obj.get("base64"):
            return message_obj["base64"]

        # Se for um documentWithCaptionMessage, pega o payload aninhado
        if "documentWithCaptionMessage" in message_obj:
            nested = message_obj["documentWithCaptionMessage"].get("message")
            if isinstance(nested, dict):
                message_obj = nested

        # Alguns campos do webhook trazem o base64 diretamente
        for key in ("pttMessage", "audioMessage", "documentMessage", "imageMessage"):
            if key in message_obj:
                media_meta = message_obj[key]
                if isinstance(media_meta, dict):
                    b64 = media_meta.get("base64", "")
                    if b64:
                        return b64

        # Busca via API (fallback seguindo padrão n8n do usuário)
        try:
            msg_id = data.get("key", {}).get("id")
            if msg_id:
                # O endpoint espera {"message": {"key": {"id": "..."}}}
                logger.debug(f"[Input] Buscando Base64 via API para mensagem {msg_id}")
                return await self._client.get_base64_from_media({"key": {"id": msg_id}})
            return ""
        except Exception as exc:
            logger.error(f"[Input] Falha ao obter base64 da mídia: {exc}")
            return ""
