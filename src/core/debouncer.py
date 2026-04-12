"""
src/core/debouncer.py — DriClaw
Gerencia o agrupamento de mensagens (debounce) para evitar respostas picadas.
"""
import asyncio
import logging
from typing import Awaitable, Callable, Dict, List

import config
from src.interface.whatsapp_input import ParsedMessage

logger = logging.getLogger(__name__)

class MessageDebouncer:
    """
    Acumula mensagens de um usuário por X segundos.
    Se uma nova mensagem chega antes do timer acabar, o timer reseta.
    Quando o timer expira, chama o callback com a mensagem agrupada.
    """

    def __init__(self, callback: Callable[[ParsedMessage], Awaitable[None]]):
        self._callback = callback
        self._buffers: Dict[str, List[ParsedMessage]] = {}
        self._timers: Dict[str, asyncio.TimerHandle] = {}
        self._wait_seconds = config.WHATSAPP_DEBOUNCE_SECONDS

    async def add_message(self, message: ParsedMessage):
        """Adiciona uma mensagem ao buffer do usuário e (re)inicia o timer."""
        user_id = message.user_id

        # Se debounce desativado, processa imediatamente
        if self._wait_seconds <= 0:
            await self._callback(message)
            return

        # Inicializa buffer se vazio
        if user_id not in self._buffers:
            self._buffers[user_id] = []

        self._buffers[user_id].append(message)
        logger.debug(f"[Debouncer] Mensagem de {user_id} adicionada ao buffer. Total: {len(self._buffers[user_id])}")

        # Cancela timer anterior se existir
        if user_id in self._timers:
            self._timers[user_id].cancel()

        # Inicia novo timer
        loop = asyncio.get_running_loop()
        self._timers[user_id] = loop.call_later(
            self._wait_seconds,
            lambda: asyncio.create_task(self._flush(user_id))
        )

    async def _flush(self, user_id: str):
        """Agrupa o conteúdo do buffer e envia para o controller."""
        if user_id not in self._buffers or not self._buffers[user_id]:
            return

        messages = self._buffers.pop(user_id)
        if user_id in self._timers:
            self._timers.pop(user_id)

        logger.info(f"[Debouncer] Agrupando {len(messages)} mensagens para {user_id}")

        # Agrupamento de Lógica:
        # - Texto: Concatenado com \n
        # - Imagem: Pega a última imagem enviada (ou a primeira, como fallback)
        # - Metadata: Preserva o remote_jid e user_id da última mensagem

        final_text_parts = []
        last_msg = messages[-1]

        image_b64 = None
        image_mimetype = None
        respond_as_audio = False

        for msg in messages:
            if msg.text:
                final_text_parts.append(msg.text)

            # Se alguma mensagem foi audio, responder como audio (prioridade)
            if msg.respond_as_audio:
                respond_as_audio = True

            # Captura imagem se houver (sobrescreve pela última)
            if msg.image_b64:
                image_b64 = msg.image_b64
                image_mimetype = msg.image_mimetype

        grouped_msg = ParsedMessage(
            user_id=last_msg.user_id,
            remote_jid=last_msg.remote_jid,
            text="\n---\n".join(final_text_parts),
            image_b64=image_b64,
            image_mimetype=image_mimetype,
            respond_as_audio=respond_as_audio
        )

        await self._callback(grouped_msg)
