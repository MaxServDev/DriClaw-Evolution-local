"""
src/tools/reset_memory.py — Dri
Ferramenta para limpar o histórico de conversas do usuário.
"""
import logging
from typing import Any

from .base_tool import BaseTool

logger = logging.getLogger(__name__)

class ResetMemoryTool(BaseTool):
    """Ferramenta para 'esquecer' o histórico recente e começar uma conversa do zero."""

    name = "reset_memory"
    description = (
        "LIMPEZA DE MEMÓRIA (RESET): Apaga todo o histórico. "
        "É OBRIGATÓRIO usar esta ferramenta sempre que o usuário disser 'limpar', 'resetar', 'esquecer', 'zerar conversa' ou similares. "
        "NUNCA apenas responda com texto; você DEVE chamar esta ferramenta com confirm=True para que a limpeza aconteça de fato."
    )

    async def execute(self, conversation_id: str, user_id: str = "default_user", **kwargs: Any) -> str:
        """Apaga as mensagens da conversa no banco de dados."""
        confirm = kwargs.get("confirm", False)
        if not confirm:
            return "Deseja realmente que eu esqueça tudo o que conversamos até agora? Por favor, confirme."

        try:
            # Limpa o cache persistente de IDs de tools para esta conversa
            from src.memory.tool_cache_repo import ToolCacheRepository
            repo = ToolCacheRepository()
            await repo.clear_for_conversation(conversation_id)

            return "[SISTEMA_REQUISICAO_RESET] Entendido! Memória limpa. O que vamos fazer agora?"

        except Exception as e:
            logger.error(f"[ResetMemory] Erro ao limpar memória: {e}")
            return f"⚠️ Ops, tive um problema ao tentar limpar minha memória: {e}"
