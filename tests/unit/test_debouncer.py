import asyncio
from unittest.mock import AsyncMock

import pytest

from src.core.debouncer import MessageDebouncer
from src.interface.whatsapp_input import ParsedMessage


class FakeTimerHandle:
    def __init__(self):
        self.cancelled = False

    def cancel(self):
        self.cancelled = True


class FakeLoop:
    def __init__(self):
        self.handles = []

    def call_later(self, delay, callback):
        handle = FakeTimerHandle()
        self.handles.append(
            {
                "delay": delay,
                "callback": callback,
                "handle": handle,
            }
        )
        return handle


@pytest.mark.asyncio
async def test_debouncer_processa_imediatamente_quando_desativado():
    callback = AsyncMock()
    debouncer = MessageDebouncer(callback=callback)
    debouncer._wait_seconds = 0
    message = ParsedMessage(
        user_id="5562999990000",
        remote_jid="5562999990000@s.whatsapp.net",
        text="Oi",
    )

    await debouncer.add_message(message)

    callback.assert_awaited_once_with(message)


@pytest.mark.asyncio
async def test_debouncer_agrupar_texto_imagem_e_audio(monkeypatch):
    callback = AsyncMock()
    fake_loop = FakeLoop()
    debouncer = MessageDebouncer(callback=callback)
    debouncer._wait_seconds = 5

    monkeypatch.setattr(asyncio, "get_running_loop", lambda: fake_loop)

    first = ParsedMessage(
        user_id="5562999990000",
        remote_jid="5562999990000@s.whatsapp.net",
        text="Primeira parte",
        image_b64="img-1",
        image_mimetype="image/jpeg",
    )
    second = ParsedMessage(
        user_id="5562999990000",
        remote_jid="5562999990000@s.whatsapp.net",
        text="Segunda parte",
        respond_as_audio=True,
        image_b64="img-2",
        image_mimetype="image/png",
    )

    await debouncer.add_message(first)
    await debouncer.add_message(second)
    await debouncer._flush("5562999990000")

    callback.assert_awaited_once()
    grouped_message = callback.await_args.args[0]
    assert grouped_message.text == "Primeira parte\n---\nSegunda parte"
    assert grouped_message.image_b64 == "img-2"
    assert grouped_message.image_mimetype == "image/png"
    assert grouped_message.respond_as_audio is True
    assert grouped_message.remote_jid == "5562999990000@s.whatsapp.net"


@pytest.mark.asyncio
async def test_debouncer_reseta_timer_anterior_do_mesmo_usuario(monkeypatch):
    callback = AsyncMock()
    fake_loop = FakeLoop()
    debouncer = MessageDebouncer(callback=callback)
    debouncer._wait_seconds = 5

    monkeypatch.setattr(asyncio, "get_running_loop", lambda: fake_loop)

    first = ParsedMessage(
        user_id="5562999990000",
        remote_jid="5562999990000@s.whatsapp.net",
        text="Mensagem 1",
    )
    second = ParsedMessage(
        user_id="5562999990000",
        remote_jid="5562999990000@s.whatsapp.net",
        text="Mensagem 2",
    )

    await debouncer.add_message(first)
    first_handle = fake_loop.handles[0]["handle"]

    await debouncer.add_message(second)

    assert len(fake_loop.handles) == 2
    assert first_handle.cancelled is True
    callback.assert_not_awaited()
