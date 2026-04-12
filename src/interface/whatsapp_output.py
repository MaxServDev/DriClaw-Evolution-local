"""
src/interface/whatsapp_output.py — DriClaw
Handler de saída: envia respostas ao usuário via EvolutionAPI.

Strategies:
  TextOutputStrategy   — texto simples, com chunking ≤ 4096 chars
  FileOutputStrategy   — envia conteúdo .md como arquivo
  AudioOutputStrategy  — sintetiza voz com edge-tts e envia como PTT
  ErrorOutputStrategy  — envia mensagem de erro padronizada
"""
import base64
import logging
import mimetypes
import os
import tempfile
from pathlib import Path

import config

from .evolution_client import EvolutionApiClient

logger = logging.getLogger(__name__)

MAX_CHUNK = 4096  # Limite de caracteres por mensagem de texto do WhatsApp


class WhatsAppOutputHandler:
    """Decide e executa a estratégia de envio correta para cada resposta."""

    def __init__(self, client: EvolutionApiClient) -> None:
        self._client = client

    # ── Interface pública ───────────────────────────────────────────────────

    async def send(self, number: str, text: str, as_audio: bool = False) -> None:
        """Envio principal: texto ou áudio PTT conforme preferência do usuário."""
        await self._client.send_presence(number, "composing")

        if as_audio:
            await self._audio_strategy(number, text)
        else:
            await self._text_strategy(number, text)

    async def send_file(self, number: str, content: str, filename: str = "resposta.md") -> None:
        """Envia conteúdo de texto como arquivo .md."""
        await self._file_strategy(number, content, filename)

    async def send_local_media(self, number: str, file_path: str, caption: str = "", mediatype: str = "document") -> None:
        """Lê um arquivo do sistema local e envia via EvolutionAPI."""
        if not os.path.exists(file_path):
            logger.error(f"[Output] Arquivo não encontrado: {file_path}")
            return

        try:
            filename = os.path.basename(file_path)
            # Resolução dinâmica do mimetype
            mimetype, _ = mimetypes.guess_type(file_path)
            if not mimetype:
                # Fallback para tipos genéricos se não conseguir adivinhar
                mimetype = "application/pdf" if file_path.endswith(".pdf") else "application/octet-stream"

            with open(file_path, "rb") as f:
                b64 = base64.b64encode(f.read()).decode("utf-8")

            await self._client.send_media(number, b64, filename, mediatype=mediatype, mimetype=mimetype, caption=caption)
            logger.info(f"[Output] Mídia enviada: {filename} ({mediatype} | {mimetype})")
        except Exception as e:
            logger.error(f"[Output] Erro ao enviar mídia local: {e}")

    async def send_error(self, number: str, message: str = "") -> None:
        """Envia mensagem de erro padronizada ao usuário."""
        error_text = message or "⚠️ Ocorreu um erro interno. Tente novamente."
        await self._client.send_text(number, error_text)

    # ── TextOutputStrategy ──────────────────────────────────────────────────

    async def _text_strategy(self, number: str, text: str) -> None:
        """Envia texto, dividindo em chunks ≤ MAX_CHUNK em limites de palavra."""
        chunks = self._split_text(text)
        for chunk in chunks:
            await self._client.send_text(number, chunk)

    def _split_text(self, text: str) -> list[str]:
        """Divide texto em chunks sem cortar palavras ao meio."""
        if len(text) <= MAX_CHUNK:
            return [text]

        chunks: list[str] = []
        while len(text) > MAX_CHUNK:
            # Encontrar o último espaço antes do limite
            cut = text.rfind(" ", 0, MAX_CHUNK)
            if cut == -1:
                cut = MAX_CHUNK  # Palavra muito longa — corta forçado
            chunks.append(text[:cut].strip())
            text = text[cut:].strip()
        if text:
            chunks.append(text)
        return chunks

    # ── FileOutputStrategy ──────────────────────────────────────────────────

    async def _file_strategy(self, number: str, content: str, filename: str) -> None:
        """Codifica conteúdo em Base64 e envia como arquivo."""
        b64 = base64.b64encode(content.encode("utf-8")).decode("utf-8")
        await self._client.send_media(number, b64, filename, mimetype="text/markdown", caption=f"📄 {filename}")
        logger.info(f"[Output] Arquivo .md enviado via _file_strategy: {filename}")

    # ── AudioOutputStrategy ─────────────────────────────────────────────────

    async def _audio_strategy(self, number: str, text: str) -> None:
        """Sintetiza TTS com API OpenAI (nova voz) e envia como PTT (Voice Note)."""
        tmp_path: str | None = None
        try:
            from openai import AsyncOpenAI

            if not config.OPENAI_API_KEY:
                logger.warning("[Output] OPENAI_API_KEY não configurada. Fallback para texto.")
                await self._text_strategy(number, text)
                return

            await self._client.send_presence(number, "recording")
            client = AsyncOpenAI(api_key=config.OPENAI_API_KEY)

            with tempfile.NamedTemporaryFile(
                suffix=".mp3", dir=config.TMP_DIR, delete=False
            ) as tmp:
                tmp_path = tmp.name

            logger.info("[TTS] Gerando áudio via OpenAI...")
            response = await client.audio.speech.create(
                model="tts-1",
                voice="nova",  # Opções: alloy, echo, fable, onyx, nova, shimmer
                input=text
            )

            # OpenAI streaming salva direto no disco
            response.stream_to_file(tmp_path)

            audio_bytes = Path(tmp_path).read_bytes()
            b64 = base64.b64encode(audio_bytes).decode("utf-8")
            await self._client.send_audio(number, b64)

        except ImportError:
            logger.warning("[Output] lib openai ausente. Enviando como texto.")
            await self._text_strategy(number, text)
        except Exception as exc:
            logger.error(f"[Output] Erro na síntese de áudio (OpenAI): {exc}")
            await self._text_strategy(number, text)
        finally:
            # Limpeza garantida do arquivo temporário
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass
