"""
src/memory/conversation_repo.py — DriClaw
Repositório de conversas: cria ou recupera a conversa ativa do usuário.
"""
import logging
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

import aiosqlite

import config

from .db import get_connection

logger = logging.getLogger(__name__)


class ConversationRepository:
    """Gerencia o ciclo de vida das conversas no banco SQLite."""

    async def get_or_create(self, user_id: str, provider: str) -> str:
        """Retorna o ID da conversa mais recente do usuário,
        criando uma nova se não existir.
        """
        conn: aiosqlite.Connection = await get_connection()

        async with conn.execute(
            """SELECT id FROM conversations
               WHERE user_id = ?
               ORDER BY created_at DESC
               LIMIT 1""",
            (user_id,),
        ) as cursor:
            row = await cursor.fetchone()

        if row:
            return str(row["id"])

        # Nenhuma conversa existente — criar nova
        conv_id = str(uuid.uuid4())
        created_at = datetime.now(
            ZoneInfo(config.TIMEZONE)
        ).strftime("%Y-%m-%d %H:%M:%S")
        await conn.execute(
            (
                "INSERT INTO conversations "
                "(id, user_id, provider, created_at) VALUES (?, ?, ?, ?)"
            ),
            (conv_id, user_id, provider, created_at),
        )
        await conn.commit()
        logger.info(f"[ConversationRepo] Nova conversa: {conv_id} | usuário: {user_id}")
        return conv_id

    async def get_by_id(self, conv_id: str) -> dict | None:
        """Retorna os dados de uma conversa pelo ID."""
        conn: aiosqlite.Connection = await get_connection()
        async with conn.execute(
            "SELECT id, user_id, provider, created_at FROM conversations WHERE id = ?",
            (conv_id,),
        ) as cursor:
            row = await cursor.fetchone()
        return dict(row) if row else None
