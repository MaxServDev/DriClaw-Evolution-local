"""
tests/unit/test_memory.py — DriClaw
Testes de critical path da camada de memória SQLite.
Cobre: criação de conversa, save/get de mensagens, truncamento por MEMORY_WINDOW_SIZE.
"""
import os
import pytest

from src.memory.db import close_connection
from src.memory.conversation_repo import ConversationRepository
from src.memory.message_repo import MessageRepository
from src.memory.memory_manager import MemoryManager


@pytest.fixture(autouse=True)
async def reset_db():
    """Fecha e reabre a conexão entre testes para garantir isolamento."""
    yield
    await close_connection()
    # Remove o banco de teste após cada teste
    db_path = os.environ.get("DB_PATH", "./tmp/test_driclaw.db")
    if os.path.exists(db_path):
        os.remove(db_path)


# ---------------------------------------------------------------------------
# ConversationRepository
# ---------------------------------------------------------------------------

async def test_get_or_create_nova_conversa():
    """Deve criar uma nova conversa quando não existe nenhuma para o usuário."""
    repo = ConversationRepository()
    conv_id = await repo.get_or_create("5562999990000", "gemini")
    assert conv_id is not None
    assert len(conv_id) == 36  # UUID format


async def test_get_or_create_retorna_existente():
    """Deve retornar a mesma conversa em chamadas subsequentes para o mesmo usuário."""
    repo = ConversationRepository()
    conv_id_1 = await repo.get_or_create("5562999990000", "gemini")
    conv_id_2 = await repo.get_or_create("5562999990000", "gemini")
    assert conv_id_1 == conv_id_2


async def test_usuarios_diferentes_conversas_diferentes():
    """Usuários distintos devem ter conversas distintas."""
    repo = ConversationRepository()
    conv_a = await repo.get_or_create("5562111111111", "gemini")
    conv_b = await repo.get_or_create("5562222222222", "gemini")
    assert conv_a != conv_b


# ---------------------------------------------------------------------------
# MessageRepository
# ---------------------------------------------------------------------------

async def test_save_e_get_mensagem():
    """Deve salvar uma mensagem e recuperá-la corretamente."""
    conv_repo = ConversationRepository()
    msg_repo = MessageRepository()

    conv_id = await conv_repo.get_or_create("5562999990000", "gemini")
    await msg_repo.save(conv_id, "user", "Olá agente!")

    messages = await msg_repo.get_recent(conv_id, limit=10)
    assert len(messages) == 1
    assert messages[0]["role"] == "user"
    assert messages[0]["content"] == "Olá agente!"


async def test_sanitizacao_null_bytes():
    """Mensagens com null bytes devem ser sanitizadas sem quebrar o banco."""
    conv_repo = ConversationRepository()
    msg_repo = MessageRepository()

    conv_id = await conv_repo.get_or_create("5562999990000", "gemini")
    await msg_repo.save(conv_id, "user", "Texto\x00com\x00null")

    messages = await msg_repo.get_recent(conv_id, limit=10)
    assert "\x00" not in messages[0]["content"]
    assert "Textocomnull" in messages[0]["content"]


async def test_ordem_cronologica():
    """As mensagens devem ser retornadas em ordem cronológica (antigas → recentes)."""
    conv_repo = ConversationRepository()
    msg_repo = MessageRepository()

    conv_id = await conv_repo.get_or_create("5562999990000", "gemini")
    await msg_repo.save(conv_id, "user", "Primeira")
    await msg_repo.save(conv_id, "assistant", "Segunda")
    await msg_repo.save(conv_id, "user", "Terceira")

    messages = await msg_repo.get_recent(conv_id, limit=10)
    assert messages[0]["content"] == "Primeira"
    assert messages[1]["content"] == "Segunda"
    assert messages[2]["content"] == "Terceira"


# ---------------------------------------------------------------------------
# MemoryManager — MEMORY_WINDOW_SIZE truncation
# ---------------------------------------------------------------------------

async def test_memory_window_size_truncamento():
    """Deve retornar no máximo MEMORY_WINDOW_SIZE mensagens (definido como 5 no conftest)."""
    manager = MemoryManager()
    conv_id, _ = await manager.get_context("5562999990000")

    # Salvar 8 mensagens (> MEMORY_WINDOW_SIZE=5)
    for i in range(8):
        await manager.save_user_message(conv_id, "5562999990000", f"Mensagem {i}")

    _, messages = await manager.get_context("5562999990000")
    assert len(messages) <= 5


async def test_memory_manager_save_e_recupera_roles():
    """Deve salvar user, assistant e tool messages corretamente."""
    manager = MemoryManager()
    conv_id, _ = await manager.get_context("5562999990000")

    await manager.save_user_message(conv_id, "5562999990000", "pergunta do usuário")
    await manager.save_assistant_message(conv_id, "5562999990000", "resposta do agente")
    await manager.save_tool_message(conv_id, "5562999990000", "resultado da tool")

    _, messages = await manager.get_context("5562999990000")
    roles = [m["role"] for m in messages]
    assert "user" in roles
    assert "assistant" in roles
    assert "tool" in roles
