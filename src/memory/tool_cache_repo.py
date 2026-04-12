"""
src/memory/tool_cache_repo.py — DriClaw
Repositório para persistência de mapeamentos de tools (ex: índices do Gmail).
"""
import logging

import aiosqlite

from .db import get_connection

logger = logging.getLogger(__name__)

class ToolCacheRepository:
    """Gerencia o cache persistente de IDs de ferramentas para evitar perda em reboots."""

    async def save_mapping(self, conversation_id: str, tool_name: str, mapping: dict[str, str]) -> None:
        """Salva um dicionário de mapeamento (index -> real_id) no banco."""
        conn: aiosqlite.Connection = await get_connection()

        # Opcional: Limpar mapeamento anterior para esta tool nesta conversa
        await conn.execute(
            "DELETE FROM tool_cache WHERE conversation_id = ? AND tool_name = ?",
            (conversation_id, tool_name)
        )

        for index_key, value in mapping.items():
            await conn.execute(
                """INSERT INTO tool_cache (conversation_id, tool_name, index_key, value)
                   VALUES (?, ?, ?, ?)""",
                (conversation_id, tool_name, index_key, value)
            )

        await conn.commit()
        logger.debug(f"[ToolCache] {len(mapping)} itens salvos para {tool_name} | conv={conversation_id}")

    async def get_value(self, conversation_id: str, tool_name: str, index_key: str) -> str | None:
        """Recupera o valor real de um índice."""
        conn: aiosqlite.Connection = await get_connection()
        async with conn.execute(
            """SELECT value FROM tool_cache 
               WHERE conversation_id = ? AND tool_name = ? AND index_key = ?""",
            (conversation_id, tool_name, index_key)
        ) as cursor:
            row = await cursor.fetchone()
            if row:
                return row["value"]
        return None

    async def clear_for_conversation(self, conversation_id: str) -> None:
        """Limpa todo o cache de ferramentas de uma conversa (usado no Reset)."""
        conn: aiosqlite.Connection = await get_connection()
        await conn.execute("DELETE FROM tool_cache WHERE conversation_id = ?", (conversation_id,))
        await conn.commit()
