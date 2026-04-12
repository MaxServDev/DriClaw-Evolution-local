"""
src/memory/memory_manager.py — DriClaw
Facade central de memória: orquestra ConversationRepository e MessageRepository,
aplica o truncamento por MEMORY_WINDOW_SIZE para não estourar o context window do LLM.
"""
import logging

import config

from .conversation_repo import ConversationRepository
from .message_repo import MessageRepository

logger = logging.getLogger(__name__)


class MemoryManager:
    """Facade de memória. Interface única para o AgentLoop e AgentController."""

    def __init__(self) -> None:
        self._conv_repo = ConversationRepository()
        self._msg_repo = MessageRepository()

    async def get_context(self, user_id: str) -> tuple[str, list[dict]]:
        """Retorna (conversation_id, mensagens_recentes) prontos para o AgentLoop.

        O número de mensagens é limitado por MEMORY_WINDOW_SIZE para não
        estourar o context window do LLM.
        """
        conv_id = await self._conv_repo.get_or_create(user_id, config.LLM_PROVIDER)
        messages = await self._msg_repo.get_recent(conv_id, config.MEMORY_WINDOW_SIZE)
        logger.info(
            f"[MemoryManager] {len(messages)} mensagens carregadas | conv={conv_id}"
        )
        return conv_id, messages

    async def save_user_message(self, conv_id: str, user_id: str, content: str) -> None:
        """Persiste mensagem do usuário."""
        await self._msg_repo.save(conv_id, "user", content, user_id=user_id)

    async def save_assistant_message(self, conv_id: str, user_id: str, content: str) -> None:
        """Persiste resposta do assistente."""
        await self._msg_repo.save(conv_id, "assistant", content, user_id=user_id)

    async def save_tool_message(self, conv_id: str, user_id: str, content: str) -> None:
        """Persiste resultado de uma tool call."""
        await self._msg_repo.save(conv_id, "tool", content, user_id=user_id)

    async def purge_last_user_message(self, conv_id: str) -> None:
        """Remove a última mensagem do usuário (útil em caso de erro de cota)."""
        await self._msg_repo.delete_last_by_user(conv_id)

    async def add_system_notice(self, conv_id: str, notice: str) -> None:
        """Adiciona um aviso no histórico no lugar de uma mensagem falha."""
        await self._msg_repo.save_system_notice(conv_id, notice)

    async def clear_history(self, conv_id: str) -> None:
        """Remove todas as mensagens da conversa atual."""
        await self._msg_repo.delete_by_conversation(conv_id)
