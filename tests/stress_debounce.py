import asyncio
import logging
from unittest.mock import MagicMock
from src.core.agent_controller import AgentController
from src.interface.whatsapp_input import ParsedMessage

# Configura logging para vermos o debounce em ação
logging.basicConfig(level=logging.INFO)

async def test_debounce_logic():
    print("\n🚀 Iniciando Teste de Estresse: Debounce (5s)...")

    # Mocks para não disparar chamadas reais de IA/WhatsApp
    mock_provider = MagicMock()
    mock_registry = MagicMock()
    mock_memory = MagicMock()

    async def get_context_mock(uid):
        return ("conv_123", [])
    mock_memory.get_context = get_context_mock

    mock_output = MagicMock()
    async def send_mock(jid, txt, as_audio=False):
        print(f"📤 [ENVIO SIMULADO] Resposta enviada!")
    mock_output.send = send_mock

    controller = AgentController(
        provider=mock_provider,
        registry=mock_registry,
        memory=mock_memory,
        output=mock_output,
        debounce_seconds=5.0
    )

    # Sobrescreve o _do_handle para apenas imprimir a consolidação
    async def fake_do_handle(msg: ParsedMessage):
        print(f"\n✅ [CONSOLIDAÇÃO FINAL DETECTADA]")
        print(f"📝 Texto: {repr(msg.text)}")
        print(f"🖼️ Imagem: {'Sim' if msg.image_b64 else 'Não'}")
        print(f"🎙️ Áudio: {'Sim' if msg.respond_as_audio else 'Não'}")

    controller._do_handle = fake_do_handle

    # Simula o Max mandando mensagens rápidas
    m1 = ParsedMessage(user_id="max", remote_jid="max@s.whatsapp.net", text="Oi Dri,")
    m2 = ParsedMessage(user_id="max", remote_jid="max@s.whatsapp.net", text="esqueci de dizer")
    m3 = ParsedMessage(user_id="max", remote_jid="max@s.whatsapp.net", text="que é sobre Python.")

    print("📢 Enviando M1...")
    await controller.handle(m1)
    await asyncio.sleep(1) # Espera 1s

    print("📢 Enviando M2...")
    await controller.handle(m2)
    await asyncio.sleep(2) # Espera 2s

    print("📢 Enviando M3...")
    await controller.handle(m3)

    print("⏳ Aguardando timeout final de 5s...")
    await asyncio.sleep(6) # Espera passar o timeout

    print("\n🏁 Teste concluído.")

if __name__ == "__main__":
    asyncio.run(test_debounce_logic())
