import inspect
import logging
from typing import Any

import src.tools.tasks.manager as manager
from src.tools.base_tool import BaseTool

logger = logging.getLogger(__name__)

def _safe_call(func, kwargs):
    """Filtra os kwargs para passar apenas os parâmetros que a função aceita."""
    sig = inspect.signature(func)
    valid_args = {k: v for k, v in kwargs.items() if k in sig.parameters}
    return func(**valid_args)

class LocalTasksTool(BaseTool):
    """Ferramenta para gerenciamento local de tarefas (SQLite)."""

    name = "local_tasks"
    description = (
        "Gerencia tarefas locais. Ações (parâmetro 'action'):\n"
        "- 'create_task': req (description)\n"
        "- 'list_tasks': opcional (status: pending, completed, cancelled)\n"
        "- 'update_task': req (task_id), opcionais (status, description)\n"
        "- 'delete_task': req (task_id)\n"
    )

    def __init__(self):
        super().__init__()
        from database.tasks_db import init_db
        try:
            init_db()
        except Exception as e:
            logger.error(f"[LocalTasksTool] Falha ao inicializar banco: {e}")

    async def execute(self, conversation_id: str, user_id: str = "default_user", **kwargs: Any) -> Any:
        action = kwargs.pop("action", None)
        if not action:
            return {"error": "O parâmetro 'action' é obrigatório."}

        kwargs["user_id"] = user_id

        try:
            if action == "create_task":
                return _safe_call(manager.create_task, kwargs)
            elif action == "list_tasks":
                return _safe_call(manager.list_tasks, kwargs)
            elif action == "update_task":
                return _safe_call(manager.update_task, kwargs)
            elif action == "delete_task":
                return _safe_call(manager.delete_task, kwargs)
            else:
                return {"error": f"Ação '{action}' desconhecida."}
        except Exception as e:
            logger.error(f"[LocalTasksTool] Erro na execução ({action}): {e}")
            return {"error": str(e)}
