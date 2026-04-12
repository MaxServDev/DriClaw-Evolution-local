import base64
from unittest.mock import AsyncMock, MagicMock

import pytest

import config
from src.interface.whatsapp_output import WhatsAppOutputHandler


def make_client() -> MagicMock:
    client = MagicMock()
    client.send_presence = AsyncMock()
    client.send_text = AsyncMock()
    client.send_media = AsyncMock()
    client.send_audio = AsyncMock()
    return client


@pytest.mark.asyncio
async def test_send_texto_envia_presenca_e_texto():
    client = make_client()
    handler = WhatsAppOutputHandler(client=client)

    await handler.send("5562999990000@s.whatsapp.net", "Olá", as_audio=False)

    client.send_presence.assert_awaited_once_with(
        "5562999990000@s.whatsapp.net",
        "composing",
    )
    client.send_text.assert_awaited_once_with(
        "5562999990000@s.whatsapp.net",
        "Olá",
    )


@pytest.mark.asyncio
async def test_send_audio_faz_fallback_para_texto_sem_openai_key(monkeypatch):
    client = make_client()
    handler = WhatsAppOutputHandler(client=client)

    monkeypatch.setattr(config, "OPENAI_API_KEY", "")

    await handler.send("5562999990000@s.whatsapp.net", "Olá em áudio", as_audio=True)

    assert client.send_presence.await_count == 1
    client.send_audio.assert_not_awaited()
    client.send_text.assert_awaited_once_with(
        "5562999990000@s.whatsapp.net",
        "Olá em áudio",
    )


@pytest.mark.asyncio
async def test_send_file_envia_markdown_base64():
    client = make_client()
    handler = WhatsAppOutputHandler(client=client)

    await handler.send_file(
        "5562999990000@s.whatsapp.net",
        "conteudo markdown",
        "relatorio.md",
    )

    expected_b64 = base64.b64encode("conteudo markdown".encode("utf-8")).decode("utf-8")
    client.send_media.assert_awaited_once_with(
        "5562999990000@s.whatsapp.net",
        expected_b64,
        "relatorio.md",
        mimetype="text/markdown",
        caption="📄 relatorio.md",
    )


@pytest.mark.asyncio
async def test_send_local_media_envia_arquivo_existente(tmp_path):
    client = make_client()
    handler = WhatsAppOutputHandler(client=client)
    file_path = tmp_path / "imagem.png"
    file_path.write_bytes(b"imagem-binaria")

    await handler.send_local_media(
        "5562999990000@s.whatsapp.net",
        str(file_path),
        caption="Legenda",
        mediatype="image",
    )

    expected_b64 = base64.b64encode(b"imagem-binaria").decode("utf-8")
    client.send_media.assert_awaited_once_with(
        "5562999990000@s.whatsapp.net",
        expected_b64,
        "imagem.png",
        mediatype="image",
        mimetype="image/png",
        caption="Legenda",
    )


@pytest.mark.asyncio
async def test_send_local_media_ignora_arquivo_inexistente():
    client = make_client()
    handler = WhatsAppOutputHandler(client=client)

    await handler.send_local_media(
        "5562999990000@s.whatsapp.net",
        "C:/arquivo/inexistente.pdf",
    )

    client.send_media.assert_not_awaited()


@pytest.mark.asyncio
async def test_send_error_envia_padrao_ou_customizado():
    client = make_client()
    handler = WhatsAppOutputHandler(client=client)

    await handler.send_error("5562999990000@s.whatsapp.net")
    await handler.send_error("5562999990000@s.whatsapp.net", "erro customizado")

    assert client.send_text.await_count == 2
    assert client.send_text.await_args_list[0].args == (
        "5562999990000@s.whatsapp.net",
        "⚠️ Ocorreu um erro interno. Tente novamente.",
    )
    assert client.send_text.await_args_list[1].args == (
        "5562999990000@s.whatsapp.net",
        "erro customizado",
    )
