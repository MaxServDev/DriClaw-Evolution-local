import asyncio
import json
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

import config
import main
from src.interface.whatsapp_input import ParsedMessage


def make_payload() -> dict:
    return {
        "event": "messages.upsert",
        "data": {
            "key": {
                "remoteJid": "5562999990000@s.whatsapp.net",
                "fromMe": False,
                "id": "AABB1",
            },
            "message": {"conversation": "Oi"},
        },
    }


def test_webhook_rejeita_apikey_invalida():
    with TestClient(main.app) as client:
        response = client.post(
            "/webhook/whatsapp",
            headers={"apikey": "secret-invalido"},
            json=make_payload(),
        )

    assert response.status_code == 401
    assert response.json()["detail"] == "Unauthorized: Invalid API Key"


def test_webhook_rejeita_assinatura_hmac_invalida(monkeypatch):
    process_mock = AsyncMock(return_value=None)
    monkeypatch.setattr(main.input_handler, "process", process_mock)

    with TestClient(main.app) as client:
        response = client.post(
            "/webhook/whatsapp",
            headers={
                "apikey": config.EVOLUTION_WEBHOOK_SECRET,
                "x-evolution-signature": "assinatura-invalida",
                "content-type": "application/json",
            },
            data=json.dumps(make_payload()),
        )

    assert response.status_code == 401
    assert response.json()["detail"] == "Unauthorized: Invalid Signature"
    process_mock.assert_not_awaited()


def test_webhook_rejeita_json_invalido():
    with TestClient(main.app) as client:
        response = client.post(
            "/webhook/whatsapp",
            headers={
                "apikey": config.EVOLUTION_WEBHOOK_SECRET,
                "content-type": "application/json",
            },
            data="{json-invalido",
        )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid JSON in body"


def test_webhook_agenda_debounce_quando_payload_eh_valido(monkeypatch):
    parsed_message = ParsedMessage(
        user_id="5562999990000",
        remote_jid="5562999990000@s.whatsapp.net",
        text="Oi",
    )
    process_mock = AsyncMock(return_value=parsed_message)
    scheduled_coroutines = []

    def fake_create_task(coro):
        scheduled_coroutines.append(coro)
        coro.close()
        return None

    monkeypatch.setattr(main.input_handler, "process", process_mock)
    monkeypatch.setattr(asyncio, "create_task", fake_create_task)

    with TestClient(main.app) as client:
        response = client.post(
            "/webhook/whatsapp",
            headers={"apikey": config.EVOLUTION_WEBHOOK_SECRET},
            json=make_payload(),
        )

    debounce_tasks = [
        coro
        for coro in scheduled_coroutines
        if coro.cr_code.co_name == "add_message"
    ]

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    process_mock.assert_awaited_once()
    assert len(debounce_tasks) == 1
