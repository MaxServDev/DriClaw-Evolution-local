"""
src/memory/db.py — DriClaw
Conexão singleton com o banco SQLite + criação do schema inicial.
WAL mode ativo para leitura não-bloqueante.
"""
import logging
from pathlib import Path
from typing import Optional

import asyncio

import aiosqlite

import config

logger = logging.getLogger(__name__)

# Conexão singleton — reutilizada durante toda a vida do processo
_connection: Optional[aiosqlite.Connection] = None
_connection_lock = asyncio.Lock()


async def get_connection() -> aiosqlite.Connection:
    """Retorna a conexão singleton com o SQLite, criando-a se necessário.

    Usa asyncio.Lock para evitar race condition quando múltiplas
    coroutines chamam get_connection() antes da primeira inicializar.
    """
    global _connection
    if _connection is not None:
        return _connection

    async with _connection_lock:
        # Double-check: outra coroutine pode ter criado
        # enquanto esperávamos o lock.
        if _connection is not None:
            return _connection

        db_path = Path(config.DB_PATH)
        db_path.parent.mkdir(parents=True, exist_ok=True)

        _connection = await aiosqlite.connect(str(db_path))
        _connection.row_factory = aiosqlite.Row

        # WAL: permite leituras concorrentes sem bloquear escritas
        await _connection.execute("PRAGMA journal_mode=WAL")
        await _connection.execute("PRAGMA foreign_keys=OFF")

        await _create_schema(_connection)
        logger.info(f"[DB] Banco conectado: {db_path}")

    return _connection


async def _create_schema(conn: aiosqlite.Connection) -> None:
    """Cria as tabelas se não existirem (idempotente)."""
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS conversations (
            id          TEXT PRIMARY KEY,
            user_id     TEXT NOT NULL,
            provider    TEXT NOT NULL,
            created_at  TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id              TEXT PRIMARY KEY,
            conversation_id TEXT NOT NULL,
            user_id         TEXT,
            role            TEXT NOT NULL,
            content         TEXT NOT NULL,
            created_at      TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS tool_cache (
            conversation_id TEXT NOT NULL,
            tool_name       TEXT NOT NULL,
            index_key       TEXT NOT NULL,
            value           TEXT NOT NULL,
            created_at      TEXT NOT NULL DEFAULT (datetime('now')),
            PRIMARY KEY (conversation_id, tool_name, index_key)
        )
    """)
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS scheduled_routines (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     TEXT NOT NULL,
            time_hhmm   TEXT NOT NULL,
            command     TEXT NOT NULL,
            last_run    TEXT,
            created_at  TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            phone_number TEXT PRIMARY KEY,
            name         TEXT NOT NULL,
            whatsapp_lid TEXT UNIQUE,
            is_admin     INTEGER NOT NULL DEFAULT 0,
            is_active    INTEGER NOT NULL DEFAULT 1,
            created_at   TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS knowledge_base (
            id          TEXT PRIMARY KEY,
            user_id     TEXT NOT NULL,
            category    TEXT NOT NULL,
            content     TEXT NOT NULL,
            metadata    TEXT,
            created_at  TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)
    await conn.commit()
    logger.info("[DB] Schema verificado/criado.")


async def close_connection() -> None:
    """Fecha a conexão com o banco. Chamar no shutdown do FastAPI (lifespan)."""
    global _connection
    if _connection:
        await _connection.close()
        _connection = None
        logger.info("[DB] Conexão encerrada.")
