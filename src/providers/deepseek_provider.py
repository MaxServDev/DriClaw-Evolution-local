"""
src/providers/deepseek_provider.py — DriClaw
Provedor DeepSeek — usa API compatível com OpenAI via httpx.
Não requer SDK adicional: apenas httpx (já na stack).
"""
import logging

import httpx

from .base_provider import ILlmProvider

logger = logging.getLogger(__name__)

DEEPSEEK_API_URL = "https://api.deepseek.com/chat/completions"
DEEPSEEK_MODEL = "deepseek-chat"


class DeepSeekProvider(ILlmProvider):
    """Integração com DeepSeek via REST (compatível com API OpenAI)."""

    def __init__(self, api_key: str) -> None:
        self._headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        # Cliente reutilizado durante toda a vida do processo (singleton no provider)
        self._client = httpx.AsyncClient(timeout=60.0)
        logger.info(f"[DeepSeek] Provider iniciado | modelo: {DEEPSEEK_MODEL}")

    async def complete(self, messages: list[dict], system_prompt: str = "") -> str:
        """Envia mensagens ao DeepSeek e retorna o texto gerado."""
        payload_messages = []

        if system_prompt:
            payload_messages.append({"role": "system", "content": system_prompt})

        for msg in messages:
            role = msg["role"] if msg["role"] in ("user", "assistant") else "user"
            payload_messages.append({"role": role, "content": msg["content"]})

        response = await self._client.post(
            DEEPSEEK_API_URL,
            headers=self._headers,
            json={"model": DEEPSEEK_MODEL, "messages": payload_messages},
        )
        response.raise_for_status()
        result: str = response.json()["choices"][0]["message"]["content"]
        logger.debug(f"[DeepSeek] Resposta recebida ({len(result)} chars)")
        return result

    async def close(self) -> None:
        """Fecha o httpx.AsyncClient. Chamar no shutdown do FastAPI."""
        await self._client.aclose()
