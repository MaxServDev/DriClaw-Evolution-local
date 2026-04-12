"""
src/tools/enviar_mensagem.py — DriClaw
Ferramenta para envio ativo de mensagens para outros usuários (Initiate Conversation).
Restrito a administradores.
"""
import logging
from typing import Any

from src.interface.evolution_client import EvolutionApiClient
from src.memory.memory_manager import MemoryManager
from src.memory.user_repo import UserRepository
from src.tools.base_tool import BaseTool

logger = logging.getLogger(__name__)

class EnviarMensagemTool(BaseTool):
    name = "enviar_mensagem"
    description = (
        "Envia uma mensagem de texto (WhatsApp) proativamente para um número de telefone específico. "
        "Ações (parâmetro 'action'):\n"
        "- 'enviar': requer (phone_number, text)\n"
    )

    def __init__(self, client: EvolutionApiClient) -> None:
        super().__init__()
        self._client = client
        self._memory = MemoryManager()

    async def execute(self, conversation_id: str, user_id: str = "default_user", **kwargs: Any) -> Any:
        repo = UserRepository()
        if not await repo.is_admin(user_id):
            return "Acesso Negado: Esta ferramenta é restrita a administradores."

        action = kwargs.get("action")
        if action != "enviar":
            return {"error": "Parâmetro 'action' deve ser 'enviar'."}

        phone = kwargs.get("phone_number")
        text = kwargs.get("text")

        if not phone or not text:
            return {"error": "Os parâmetros 'phone_number' e 'text' são obrigatórios."}

        # Clean phone
        phone_clean = str(phone).replace("+", "").replace(" ", "").replace("-", "")

        try:
            await self._client.send_text(phone_clean, text)
            logger.info(f"[EnviarMensagemTool] Mensagem enviada para {phone_clean} a pedido de {user_id}")

            # Persistir no histórico do destinatário
            try:
                target_conv_id, _ = await self._memory.get_context(phone_clean)
                await self._memory.save_assistant_message(target_conv_id, phone_clean, text)
            except Exception as db_exc:
                logger.warning(f"[EnviarMensagemTool] Mensagem enviada mas falhou ao salvar no DB: {db_exc}")

            return {"status": "sucesso", "mensagem": f"Mensagem enviada com sucesso para {phone_clean}."}
        except Exception as e:
            logger.error(f"[EnviarMensagemTool] Falha ao enviar para {phone_clean}: {e}", exc_info=True)
            return {"status": "erro", "erro": str(e)}
