"""
src/interface/evolution_client.py — DriClaw
Adapter/Wrapper httpx para a API REST da EvolutionAPI.
Singleton do AsyncClient conforme seção 2.11 do architecture-whatsapp.md.
"""
import asyncio
import json
import logging

import httpx

import config

logger = logging.getLogger(__name__)


class EvolutionApiClient:
    """Centraliza todas as chamadas REST à EvolutionAPI.
    Injeta automaticamente headers de autenticação e URL base da instância.
    """

    def __init__(self) -> None:
        # AsyncClient singleton — criado uma única vez, reutilizado em todo o processo
        self._client = httpx.AsyncClient(
            base_url=config.EVOLUTION_API_URL,
            headers={"apikey": config.EVOLUTION_API_KEY},
            timeout=config.EVOLUTION_HTTP_TIMEOUT,
        )
        self._instance = config.EVOLUTION_INSTANCE
        self._max_retries = max(config.EVOLUTION_HTTP_MAX_RETRIES, 1)
        logger.info(f"[EvoClient] Iniciado | instância: {self._instance}")

    def set_instance(self, instance_name: str) -> None:
        """Atualiza a instância ativa da Evolution para envios futuros."""
        candidate = (instance_name or "").strip()
        if not candidate or candidate == self._instance:
            return
        logger.info(
            "[EvoClient] Atualizando instância ativa: %s -> %s",
            self._instance,
            candidate,
        )
        self._instance = candidate

    # ── Envio de mensagens ──────────────────────────────────────────────────

    async def send_text(self, number: str, text: str) -> None:
        """Envia mensagem de texto. Resolve LID automaticamente antes de enviar."""
        resolved = await self.resolve_number(number)
        await self._post(
            f"/message/sendText/{self._instance}",
            {"number": resolved, "text": text, "delay": 1200},
        )

    async def resolve_number(self, jid: str) -> str:
        """Resolve @lid para número de telefone via contacts API.
        Se falhar ou der 404, retorna o JID original (melhor esforço).
        """
        if "@lid" not in jid:
            return jid  # Já é número normal

        lid_only = jid.split("@")[0]
        try:
            resp = await self._client.get(
                f"/contact/findAll/{self._instance}",
                params={"where": json.dumps({"jid": jid})},
            )
            if resp.status_code == 200:
                data = resp.json()
                contacts = data if isinstance(data, list) else data.get("contacts", [])
                for c in contacts:
                    phone = c.get("phoneNumber") or c.get("number") or ""
                    if phone and "@" not in phone and phone != lid_only:
                        logger.info(f"[EvoClient] LID {lid_only} → telefone {phone}")
                        return phone
            else:
                logger.debug(f"[EvoClient] Busca de contato retornou {resp.status_code}. Usando JID original.")
        except Exception as exc:
            logger.warning(f"[EvoClient] Falha ao resolver LID {lid_only}: {exc}")

        return jid

    async def send_media(
        self, number: str, base64_content: str, filename: str, mediatype: str = "document", mimetype: str = "application/octet-stream", caption: str = ""
    ) -> None:
        """Envia documento/imagem/arquivo como Base64. Resolve LID automaticamente."""
        resolved = await self.resolve_number(number)
        await self._post(
            f"/message/sendMedia/{self._instance}",
            {
                "number": resolved,
                "mediatype": mediatype,
                "mimetype": mimetype,
                "media": base64_content,
                "fileName": filename,
                "caption": caption,
                "delay": 1200,
            },
        )

    async def send_audio(self, number: str, base64_content: str) -> None:
        """Envia áudio PTT (Voice Note) como Base64. Resolve LID automaticamente."""
        resolved = await self.resolve_number(number)
        await self._post(
            f"/message/sendWhatsAppAudio/{self._instance}",
            {
                "number": resolved,
                "audio": base64_content,
                "encoding": True,
                "delay": 1200,
            },
        )

    async def send_presence(self, number: str, presence: str = "composing") -> None:
        """Envia indicador de presença (composing / recording / paused)."""
        try:
            await self._post(
                f"/chat/sendPresence/{self._instance}",
                {"number": number, "presence": presence, "delay": 1200},
            )
        except Exception as exc:
            # Presença não é crítica — falha silenciosa com log
            logger.warning(f"[EvoClient] Falha ao enviar presença: {exc}")

    async def mark_message_read(self, jid: str, message_id: str) -> None:
        """Marca uma mensagem como lida no WhatsApp.

        Args:
            jid: JID completo do chat (ex: 5511...@s.whatsapp.net)
            message_id: ID da mensagem a marcar como lida
        """
        try:
            # A Evolution API espera o remoteJid completo (com @s.whatsapp.net)
            remote_jid = jid if "@" in jid else f"{jid}@s.whatsapp.net"
            await self._post(
                f"/chat/markMessageAsRead/{self._instance}",
                {"readMessages": [{"remoteJid": remote_jid, "fromMe": False, "id": message_id}]},
            )
            logger.debug(f"[EvoClient] Mensagem {message_id} marcada como lida")
        except Exception as exc:
            logger.warning(f"[EvoClient] Falha ao marcar como lida: {exc}")

    async def get_base64_from_media(self, message: dict) -> str:
        """Baixa a mídia de uma mensagem e retorna como Base64."""
        response = await self._client.post(
            f"/chat/getBase64FromMediaMessage/{self._instance}",
            json={"message": message},
        )
        response.raise_for_status()
        return response.json().get("base64", "")

    # ── Internals ───────────────────────────────────────────────────────────

    async def _post(self, path: str, body: dict) -> dict:
        # Log resumido do payload para debug, omitindo Base64 longo
        debug_body = {
            k: (v[:50] + "..." if isinstance(v, str) and len(v) > 100 else v)
            for k, v in body.items()
        }
        logger.info(f"[EvoClient] POST {path} | payload={debug_body}")

        wait_seconds = 1
        retryable_status = {408, 429, 500, 502, 503, 504}

        for attempt in range(1, self._max_retries + 1):
            try:
                response = await self._client.post(path, json=body)

                if response.status_code in retryable_status:
                    if attempt < self._max_retries:
                        logger.warning(
                            "[EvoClient] HTTP %s em %s (tentativa %s/%s). "
                            "Nova tentativa em %ss.",
                            response.status_code,
                            path,
                            attempt,
                            self._max_retries,
                            wait_seconds,
                        )
                        await asyncio.sleep(wait_seconds)
                        wait_seconds *= 2
                        continue

                if not response.is_success:
                    logger.error(
                        "[EvoClient] HTTP %s em %s | body=%s | resp=%s",
                        response.status_code,
                        path,
                        debug_body,
                        response.text[:300],
                    )

                response.raise_for_status()

                try:
                    return response.json()
                except ValueError:
                    return {}

            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                if attempt >= self._max_retries:
                    logger.error(
                        "[EvoClient] Falha de rede em %s apos %s "
                        "tentativas: %r",
                        path,
                        attempt,
                        exc,
                    )
                    raise

                logger.warning(
                    "[EvoClient] Falha de rede em %s (tentativa %s/%s): %r. "
                    "Nova tentativa em %ss.",
                    path,
                    attempt,
                    self._max_retries,
                    exc,
                    wait_seconds,
                )
                await asyncio.sleep(wait_seconds)
                wait_seconds *= 2

        msg = f"Falha inesperada ao postar para Evolution: {path}"
        raise RuntimeError(msg)

    async def close(self) -> None:
        """Fechar o AsyncClient no shutdown do FastAPI (lifespan)."""
        await self._client.aclose()
        logger.info("[EvoClient] AsyncClient fechado.")
