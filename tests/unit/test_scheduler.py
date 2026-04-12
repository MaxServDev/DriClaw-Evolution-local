import asyncio
import os
from datetime import datetime as real_datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from src.core.scheduler import DynamicScheduler
from src.memory.db import close_connection, get_connection


class FixedDateTime:
    @classmethod
    def now(cls, tz=None):
        base = real_datetime(2026, 4, 7, 8, 3, 10)
        if tz is not None:
            return tz.localize(base)
        return base


class MidnightDateTime:
    @classmethod
    def now(cls, tz=None):
        base = real_datetime(2026, 4, 7, 0, 0, 12)
        if tz is not None:
            return tz.localize(base)
        return base


@pytest.fixture(autouse=True)
async def reset_db():
    yield
    await close_connection()
    db_path = os.environ.get("DB_PATH", "./tmp/test_driclaw.db")
    if os.path.exists(db_path):
        os.remove(db_path)


@pytest.mark.asyncio
async def test_scheduler_skip_missed_rotinas_marcar_somente_atrasadas(monkeypatch):
    import src.core.scheduler as scheduler_module

    monkeypatch.setattr(scheduler_module, "datetime", FixedDateTime)
    conn = await get_connection()
    await conn.execute(
        "INSERT INTO scheduled_routines "
        "(user_id, time_hhmm, command, last_run) VALUES (?, ?, ?, ?)",
        ("5562999990000", "08:00", "/atrasada", None),
    )
    await conn.execute(
        "INSERT INTO scheduled_routines "
        "(user_id, time_hhmm, command, last_run) VALUES (?, ?, ?, ?)",
        ("5562999990000", "08:02", "/ainda-valida", None),
    )
    await conn.commit()

    scheduler = DynamicScheduler(controller=MagicMock())

    await scheduler._skip_missed_routines()

    async with conn.execute(
        "SELECT command, last_run FROM scheduled_routines ORDER BY time_hhmm"
    ) as cursor:
        rows = await cursor.fetchall()

    assert rows[0]["command"] == "/atrasada"
    assert rows[0]["last_run"] == "2026-04-07"
    assert rows[1]["command"] == "/ainda-valida"
    assert rows[1]["last_run"] is None


@pytest.mark.asyncio
async def test_scheduler_nao_marca_rotinas_futuras_na_virada_do_dia(monkeypatch):
    import src.core.scheduler as scheduler_module

    monkeypatch.setattr(scheduler_module, "datetime", MidnightDateTime)
    conn = await get_connection()
    await conn.execute(
        "INSERT INTO scheduled_routines "
        "(user_id, time_hhmm, command, last_run) VALUES (?, ?, ?, ?)",
        ("5562999990000", "07:30", "/manha", None),
    )
    await conn.execute(
        "INSERT INTO scheduled_routines "
        "(user_id, time_hhmm, command, last_run) VALUES (?, ?, ?, ?)",
        ("5562999990000", "10:30", "/financeiro", None),
    )
    await conn.commit()

    scheduler = DynamicScheduler(controller=MagicMock())

    await scheduler._skip_missed_routines()

    async with conn.execute(
        "SELECT command, last_run FROM scheduled_routines ORDER BY time_hhmm"
    ) as cursor:
        rows = await cursor.fetchall()

    assert rows[0]["command"] == "/manha"
    assert rows[0]["last_run"] is None
    assert rows[1]["command"] == "/financeiro"
    assert rows[1]["last_run"] is None


@pytest.mark.asyncio
async def test_scheduler_dispara_rotina_elegivel_e_atualiza_last_run(monkeypatch):
    import src.core.scheduler as scheduler_module

    monkeypatch.setattr(scheduler_module, "datetime", FixedDateTime)
    controller = MagicMock()
    controller.handle = AsyncMock()
    scheduler = DynamicScheduler(controller=controller)
    scheduler._running = True
    conn = await get_connection()
    await conn.execute(
        "INSERT INTO scheduled_routines "
        "(user_id, time_hhmm, command, last_run) VALUES (?, ?, ?, ?)",
        ("5562999990000", "08:02", "/executar", None),
    )
    await conn.execute(
        "INSERT INTO scheduled_routines "
        "(user_id, time_hhmm, command, last_run) VALUES (?, ?, ?, ?)",
        ("5562999990000", "08:00", "/fora-da-janela", None),
    )
    await conn.execute(
        "INSERT INTO scheduled_routines "
        "(user_id, time_hhmm, command, last_run) VALUES (?, ?, ?, ?)",
        ("5562999990000", "08:03", "/ja-executada", "2026-04-07"),
    )
    await conn.commit()

    original_sleep = asyncio.sleep

    async def fake_sleep(_seconds):
        scheduler._running = False
        await original_sleep(0)

    monkeypatch.setattr(scheduler_module.asyncio, "sleep", fake_sleep)

    await scheduler._poll_database_task()

    controller.handle.assert_awaited_once()


    parsed_message = controller.handle.await_args.args[0]
    assert parsed_message.user_id == "5562999990000"
    assert parsed_message.remote_jid == "5562999990000@s.whatsapp.net"
    assert parsed_message.text == "[ACIONAMENTO AUTOMÁTICO] /executar"

    async with conn.execute(
        "SELECT command, last_run FROM scheduled_routines ORDER BY time_hhmm"
    ) as cursor:
        rows = await cursor.fetchall()

    assert rows[0]["command"] == "/fora-da-janela"
    assert rows[0]["last_run"] is None
    assert rows[1]["command"] == "/executar"
    assert rows[1]["last_run"] == "2026-04-07"
    assert rows[2]["command"] == "/ja-executada"
    assert rows[2]["last_run"] == "2026-04-07"


@pytest.mark.asyncio
async def test_scheduler_safe_handle_suprime_excecao_do_controller():
    controller = MagicMock()
    controller.handle = AsyncMock(side_effect=RuntimeError("falha simulada"))
    scheduler = DynamicScheduler(controller=controller)

    await scheduler._safe_handle(
        MagicMock(
            user_id="5562999990000",
            remote_jid="5562999990000@s.whatsapp.net",
            text="[ACIONAMENTO AUTOMÁTICO] /teste",
        )
    )

    controller.handle.assert_awaited_once()

