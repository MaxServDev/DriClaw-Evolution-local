"""
src/tools/script_executor.py — DriClaw
Ferramenta para execução de scripts internos das Skills.
Permite que o "Cérebro" execute procedimentos Python complexos de forma isolada.
"""
import logging
import traceback
from typing import Any

from src.tools.base_tool import BaseTool

logger = logging.getLogger(__name__)

class ScriptExecutorTool(BaseTool):
    """Executa trechos de código Python fornecidos ou referenciados pela Skill."""

    name = "script_executor"
    description = (
        "Executa procedimentos Python complexos. "
        "Argumentos: 'code' (string com o código a executar).\n"
        "O código tem acesso a um ambiente Python padrão. "
        "Use para processamento de dados, transformações complexas ou automações customizadas da Skill."
    )

    async def execute(self, conversation_id: str, user_id: str = "default_user", **kwargs: Any) -> Any:
        from src.memory.user_repo import UserRepository
        repo = UserRepository()
        if not await repo.is_admin(user_id):
            return "Acesso Negado: Esta ferramenta é restrita ao administrador do sistema."
        code = kwargs.get("code")
        if not code:
            return {"error": "Nenhum código fornecido para execução."}

        logger.info(f"[ScriptExecutor] Executando bloco de código ({len(code)} chars)")

        # Ambiente de execução (Globals e Locals compartilhados para visibilidade de funções)
        namespace = {"result": None}

        try:
            # Execução controlada
            exec(code, namespace)
            return {"status": "success", "output": namespace.get("result")}
        except Exception as e:
            error_msg = traceback.format_exc()
            logger.error(f"[ScriptExecutor] Erro na execução: {e}\n{error_msg}")
            return {"status": "error", "message": str(e)}
