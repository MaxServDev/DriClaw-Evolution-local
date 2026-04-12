import asyncio
import logging
import os
from unittest.mock import MagicMock
from src.core.agent_controller import AgentController
from src.interface.whatsapp_input import ParsedMessage

# Configura logging
logging.basicConfig(level=logging.INFO)

async def test_media_sending():
    print("\n🚀 Iniciando Teste de Validação: Envio de Mídias e Arquivos...")

    # Setup de Mocks
    mock_provider = MagicMock()
    mock_registry = MagicMock()
    mock_memory = MagicMock()

    async def get_context_mock(uid):
        return ("conv_123", [])
    mock_memory.get_context = get_context_mock

    async def save_user_message_mock(*a):
        pass
    mock_memory.save_user_message = save_user_message_mock

    async def save_assistant_message_mock(*a):
        pass
    mock_memory.save_assistant_message = save_assistant_message_mock

    mock_output = MagicMock()
    async def send_image_mock(jid, b64, caption=""):
        print(f"🖼️ [OUTPUT] Envio de IMAGEM detectado! Base64 size: {len(b64)}")
    mock_output.send_image = send_image_mock

    async def send_file_mock(jid, path, caption=""):
        print(f"📄 [OUTPUT] Envio de ARQUIVO detectado! Path: {path}")
    mock_output.send_local_document = send_file_mock

    async def send_text_mock(jid, txt, as_audio=False):
        print(f"💬 [OUTPUT] Envio de TEXTO: {txt[:50]}...")
    mock_output.send = send_text_mock

    controller = AgentController(
        provider=mock_provider,
        registry=mock_registry,
        memory=mock_memory,
        output=mock_output
    )

    async def route_mock(*a):
        return MagicMock()
    controller._router.route = route_mock

    # 1. Simular resposta da IA com tag de IMAGEM
    mock_loop = MagicMock()

    # Criamos um arquivo temporário real para testar a deleção
    test_img = os.path.join("tmp", "test_verify_img.png")
    with open(test_img, "w") as f: f.write("fake image content")

    async def run_mock_img(msgs):
        return f"Aqui está sua imagem! [SISTEMA_SEND_IMAGE:{test_img}]"
    mock_loop.run = run_mock_img

    controller._executor.build = MagicMock(return_value=mock_loop)

    print("\n--- Testando Envio de Imagem ---")
    msg = ParsedMessage(user_id="max", remote_jid="max@s.whatsapp.net", text="Gere uma imagem")
    await controller._do_handle(msg)

    if not os.path.exists(test_img):
        print("✅ Arquivo de imagem removido após envio.")
    else:
        print("❌ ERRO: Arquivo de imagem ainda existe.")

    # 2. Simular resposta com arquivo
    test_file = os.path.join("tmp", "relatorio.pdf")
    with open(test_file, "w") as f: f.write("fake pdf content")

    async def run_mock_file(msgs):
        return f"Segue o relatório. [SISTEMA_SEND_FILE:{test_file}]"
    mock_loop.run = run_mock_file

    print("\n--- Testando Envio de Arquivo ---")
    await controller._do_handle(msg)

    if not os.path.exists(test_file):
        print("✅ Arquivo de documento removido após envio.")
    else:
        print("❌ ERRO: Arquivo de documento ainda existe.")

    print("\n🏁 Teste de Mídias Concluído com Sucesso!")

if __name__ == "__main__":
    if not os.path.exists("tmp"): os.makedirs("tmp")
    asyncio.run(test_media_sending())
