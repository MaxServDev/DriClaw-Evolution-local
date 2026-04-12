"""
tests/unit/test_input_security.py — DriClaw
Testes de critical path de segurança do WhatsAppInputHandler.
Cobre: secret inválido, fromMe, grupo, whitelist, extração de texto.
"""
from unittest.mock import AsyncMock, MagicMock

from src.interface.whatsapp_input import WhatsAppInputHandler, ParsedMessage


# ---------------------------------------------------------------------------
# Fixtures e helpers
# ---------------------------------------------------------------------------

def make_client() -> MagicMock:
    """Cria um mock do EvolutionApiClient."""
    client = MagicMock()
    client.get_base64_from_media = AsyncMock(return_value="")
    client.resolve_number = AsyncMock(side_effect=lambda jid: jid)
    client.mark_message_read = AsyncMock(return_value=None)
    client.send_text = AsyncMock(return_value=None)
    return client


def make_payload(
    remote_jid: str = "5562999990000@s.whatsapp.net",
    from_me: bool = False,
    text: str = "Olá agente",
    event: str = "MESSAGES_UPSERT",
) -> dict:
    """Cria um payload mínimo de webhook MESSAGES_UPSERT."""
    return {
        "event": event,
        "data": {
            "key": {"remoteJid": remote_jid, "fromMe": from_me, "id": "AABB1"},
            "message": {"conversation": text},
        },
    }


VALID_SECRET = "test-webhook-secret"  # Configurado em conftest.py


# ---------------------------------------------------------------------------
# Guard 1: Secret inválido → descartar
# ---------------------------------------------------------------------------

async def test_secret_invalido_retorna_none():
    """Requisição com apikey errada deve retornar None (handler envia 401)."""
    handler = WhatsAppInputHandler(client=make_client())
    result = await handler.process("SECRET-ERRADO", make_payload())
    assert result is None


async def test_secret_valido_processa():
    """Requisição com apikey correta deve retornar ParsedMessage."""
    handler = WhatsAppInputHandler(client=make_client())
    result = await handler.process(VALID_SECRET, make_payload())
    assert result is not None
    assert isinstance(result, ParsedMessage)


# ---------------------------------------------------------------------------
# Guard 2: Evento incorreto → descartar
# ---------------------------------------------------------------------------

async def test_evento_ignorado_retorna_none():
    """Eventos diferentes de MESSAGES_UPSERT devem ser descartados."""
    handler = WhatsAppInputHandler(client=make_client())
    result = await handler.process(VALID_SECRET, make_payload(event="SEND_MESSAGE"))
    assert result is None


# ---------------------------------------------------------------------------
# Guard 3: fromMe=True → descartar (evitar loop)
# ---------------------------------------------------------------------------

async def test_fromme_true_retorna_none():
    """Eco próprio do bot (fromMe=True) deve ser descartado silenciosamente."""
    handler = WhatsAppInputHandler(client=make_client())
    result = await handler.process(VALID_SECRET, make_payload(from_me=True))
    assert result is None


# ---------------------------------------------------------------------------
# Guard 4: Mensagem de grupo → descartar
# ---------------------------------------------------------------------------

async def test_mensagem_grupo_retorna_none():
    """Mensagens de grupo (@g.us) devem ser descartadas."""
    handler = WhatsAppInputHandler(client=make_client())
    result = await handler.process(
        VALID_SECRET, make_payload(remote_jid="120363123456@g.us")
    )
    assert result is None


# ---------------------------------------------------------------------------
# Guard 5: Número fora da whitelist → descartar
# ---------------------------------------------------------------------------

async def test_numero_nao_autorizado_retorna_none():
    """Números fora da WHATSAPP_ALLOWED_NUMBERS devem ser descartados."""
    handler = WhatsAppInputHandler(client=make_client())
    result = await handler.process(
        VALID_SECRET, make_payload(remote_jid="5511000000000@s.whatsapp.net")
    )
    assert result is None


# ---------------------------------------------------------------------------
# Extração de texto
# ---------------------------------------------------------------------------

async def test_extrai_texto_conversacao():
    """Campo 'conversation' deve ser extraído como texto."""
    handler = WhatsAppInputHandler(client=make_client())
    result = await handler.process(VALID_SECRET, make_payload(text="Olá DriClaw!"))
    assert result is not None
    assert result.text == "Olá DriClaw!"
    assert result.user_id == "5562999990000"
    assert result.respond_as_audio is False


async def test_extrai_texto_extendido():
    """Campo 'extendedTextMessage.text' deve ser extraído como texto."""
    payload = {
        "event": "MESSAGES_UPSERT",
        "data": {
            "key": {"remoteJid": "5562999990000@s.whatsapp.net", "fromMe": False},
            "message": {"extendedTextMessage": {"text": "Mensagem longa aqui"}},
        },
    }
    handler = WhatsAppInputHandler(client=make_client())
    result = await handler.process(VALID_SECRET, payload)
    assert result is not None
    assert result.text == "Mensagem longa aqui"


async def test_payload_com_numero_explicito_dispensa_de_para():
    """Se payload trouxer número, não deve depender de LID mapping."""
    payload = {
        "event": "messages.upsert",
        "data": {
            "key": {
                "remoteJid": "3f8c2ba1c3f@lid",
                "fromMe": False,
                "id": "AABB2",
            },
            "sender": {
                "number": "5562999990000",
            },
            "message": {
                "conversation": "Teste com numero explicito",
            },
        },
    }

    client = make_client()
    handler = WhatsAppInputHandler(client=client)
    result = await handler.process(VALID_SECRET, payload)

    assert result is not None
    assert result.user_id == "5562999990000"
    assert result.remote_jid == "5562999990000@s.whatsapp.net"
    client.resolve_number.assert_not_awaited()


# ---------------------------------------------------------------------------
# Output Handler: Chunking
# ---------------------------------------------------------------------------

from src.interface.whatsapp_output import WhatsAppOutputHandler, MAX_CHUNK


def test_split_texto_curto():
    """Texto menor que MAX_CHUNK deve retornar 1 chunk."""
    handler = WhatsAppOutputHandler(client=make_client())
    chunks = handler._split_text("Texto curto")
    assert chunks == ["Texto curto"]


def test_split_texto_longo_nao_corta_palavra():
    """Texto longo deve ser dividido em limites de palavra."""
    texto = ("palavra " * 700).strip()  # ~4900 chars
    handler = WhatsAppOutputHandler(client=make_client())
    chunks = handler._split_text(texto)
    assert len(chunks) >= 2
    for chunk in chunks:
        assert len(chunk) <= MAX_CHUNK
        assert not chunk.endswith(" ")
