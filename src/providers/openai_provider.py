"""
src/providers/openai_provider.py — DriClaw
Provedor OpenAI (GPT-4o).
"""
import logging
import os

from openai import AsyncOpenAI

from .base_provider import ILlmProvider

logger = logging.getLogger(__name__)

OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o")


class OpenAIProvider(ILlmProvider):
    """Integração com OpenAI usando a biblioteca oficial async."""

    def __init__(self, api_key: str) -> None:
        self._client = AsyncOpenAI(api_key=api_key)
        self._model_name = OPENAI_MODEL
        logger.info(f"[OpenAI] Provider iniciado | modelo: {self._model_name}")

    async def complete(self, messages: list[dict], system_prompt: str = "") -> str:
        """Envia mensagens à OpenAI e retorna o texto gerado."""
        if not messages:
            return ""

        formatted_messages = []
        if system_prompt:
            formatted_messages.append({"role": "system", "content": system_prompt})

        for msg in messages:
            role = msg["role"]
            content = msg.get("content", "")

            # Formatação de conteúdo (incluindo imagens se houver)
            parts = [{"type": "text", "text": content}]

            if msg.get("image_b64") and msg.get("image_mimetype"):
                parts.append({
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:{msg['image_mimetype']};base64,{msg['image_b64']}"
                    }
                })

            formatted_messages.append({"role": role, "content": parts if len(parts) > 1 else content})

        try:
            response = await self._client.chat.completions.create(
                model=self._model_name,
                messages=formatted_messages,
                temperature=0.4,
            )
            result = response.choices[0].message.content or ""
            logger.debug(f"[OpenAI] Resposta recebida ({len(result)} chars)")
            return result
        except Exception as e:
            logger.error(f"[OpenAI] Erro na chamada: {e}")
            return f"⚠️ [SISTEMA] Erro na conexão com OpenAI: {str(e)}"
