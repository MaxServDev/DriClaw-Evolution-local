"""
src/memory/message_repo.py — DriClaw
Repositório de mensagens: persiste e recupera histórico conversacional.
"""
import logging
import uuid
from datetime import datetime
from typing import Optional
from zoneinfo import ZoneInfo

import aiosqlite

import config

from .db import get_connection

logger = logging.getLogger(__name__)


class MessageRepository:
    """Gerencia persistência e recuperação de mensagens no SQLite."""

    async def save(
        self,
        conversation_id: str,
        role: str,
        content: str,
        user_id: Optional[str] = None,
    ) -> None:
        """Salva uma mensagem. Sanitiza null bytes que quebram queries SQLite."""
        conn: aiosqlite.Connection = await get_connection()
        msg_id = str(uuid.uuid4())
        created_at = datetime.now(
            ZoneInfo(config.TIMEZONE)
        ).strftime("%Y-%m-%d %H:%M:%S")

        # Sanitização: remove null bytes (EC-02 do memory.md)
        clean_content = content.replace("\x00", "")

        await conn.execute(
            (
                "INSERT INTO messages "
                "(id, conversation_id, user_id, role, content, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)"
            ),
            (msg_id, conversation_id, user_id, role, clean_content, created_at),
        )
        await conn.commit()
        logger.debug(f"[MessageRepo] Mensagem salva | role={role} | conv={conversation_id} | user={user_id}")

    async def get_recent(self, conversation_id: str, limit: int) -> list[dict]:
        """Retorna as N mensagens mais recentes em ordem cronológica (mais antigas primeiro)."""
        conn: aiosqlite.Connection = await get_connection()
        async with conn.execute(
            """SELECT role, content
               FROM messages
               WHERE conversation_id = ?
               ORDER BY created_at DESC, rowid DESC
               LIMIT ?""",
            (conversation_id, limit),
        ) as cursor:
            rows = await cursor.fetchall()

        return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]

    async def delete_last_by_user(self, conversation_id: str) -> int:
        """Deleta a última mensagem enviada pelo usuário nesta conversa.
        Retorna o número de linhas deletadas.
        """
        conn: aiosqlite.Connection = await get_connection()
        # Subquery para pegar o ID da última mensagem 'user'
        await conn.execute(
            """DELETE FROM messages 
               WHERE id = (
                   SELECT id FROM messages 
                   WHERE conversation_id = ? AND role = 'user'
                   ORDER BY created_at DESC, rowid DESC 
                   LIMIT 1
               )""",
            (conversation_id,),
        )
        await conn.commit()
        return 1

    async def delete_by_conversation(self, conversation_id: str) -> None:
        """Deleta todas as mensagens de uma conversa específica."""
        conn: aiosqlite.Connection = await get_connection()
        await conn.execute(
            "DELETE FROM messages WHERE conversation_id = ?",
            (conversation_id,),
        )
        await conn.commit()
        logger.info(f"[MessageRepo] Histórico limpo para a conversa {conversation_id}")

    async def keep_last_n(self, conversation_id: str, n: int) -> None:
        """Deleta as mensagens antigas, mantendo apenas as últimas N."""
        conn: aiosqlite.Connection = await get_connection()
        await conn.execute(
            """
            DELETE FROM messages 
            WHERE conversation_id = ? 
            AND id NOT IN (
                SELECT id FROM messages 
                WHERE conversation_id = ? 
                ORDER BY created_at DESC, rowid DESC 
                LIMIT ?
            )
            """,
            (conversation_id, conversation_id, n)
        )
        await conn.commit()
        logger.info(f"[MessageRepo] Histórico podado para a conversa {conversation_id}, mantendo as últimas {n}.")

    async def save_system_notice(self, conversation_id: str, notice_text: str) -> None:
        """Salva uma mensagem especial do sistema (marcada como assistant ou system)
        para compor o histórico após um erro.
        """
        await self.save(conversation_id, "assistant", f"⚠️ [SISTEMA]: {notice_text}")
