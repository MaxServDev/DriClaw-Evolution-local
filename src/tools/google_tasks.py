"""
src/tools/google_tasks.py — DriClaw
Ferramenta para operações de CRUD no Google Tasks API.
"""
import asyncio
import logging
import os
from typing import Any

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

import config
from src.tools.base_tool import BaseTool

logger = logging.getLogger(__name__)

class GoogleTasksTool(BaseTool):
    """Tool para integração com Google Tasks via Tasks API v1."""

    name = "google_tasks"
    description = (
        "Gerencia tarefas no Google Tasks. Operações (action): 'list', 'list_tasklists', 'create', 'update', 'delete'.\n"
        "- 'list': Lista tarefas. Argumento opcional: 'tasklist' (nome da lista; padrão: lista principal do usuário).\n"
        "- 'list_tasklists': Lista TODAS as listas de tarefas disponíveis (nome e id). Use para descobrir o nome correto de uma lista.\n"
        "- 'create': Cria uma tarefa. Argumentos: 'title', 'notes', 'due' (RFC 3339), 'tasklist' (opcional).\n"
        "- 'update': Atualiza uma tarefa. Use 'task_id' e campos como 'title', 'notes', 'status' ('completed' ou 'needsAction').\n"
        "- 'delete': Remove uma tarefa. Use 'task_id'."
    )

    def __init__(self):
        self.service = None
        self.tasklists_cache = {}
        self.tasklist_id = "@default"
        try:
            from src.memory.tool_cache_repo import ToolCacheRepository
            self._cache_repo = ToolCacheRepository()
        except ImportError:
            self._cache_repo = None

    def _ensure_service(self):
        """Garante que o serviço está pronto e o token está válido."""
        token_path = os.path.join(config.BASE_DIR, "token.json")
        creds = None

        if os.path.exists(token_path):
            try:
                creds = Credentials.from_authorized_user_file(token_path, config.GOOGLE_API_SCOPES)
                if creds and creds.expired and creds.refresh_token:
                    logger.info("[GoogleTasks] Renovando token expirado...")
                    creds.refresh(Request())
                    with open(token_path, 'w') as token:
                        token.write(creds.to_json())
            except Exception as e:
                logger.error(f"[GoogleTasks] Erro ao renovar token: {e}")
                creds = None

        if not creds:
            logger.warning("[GoogleTasks] Nenhuma credencial válida encontrada.")
            return False

        if not self.service:
            self.service = build('tasks', 'v1', credentials=creds)
            logger.info("[GoogleTasks] Serviço inicializado. Usando '@default' como lista principal.")

        return True

    async def _retry_with_backoff(self, func, max_retries: int = 3, base_delay: float = 1.0):
        """Retry logic com exponential backoff para falhas transitórias."""
        last_error = None
        for attempt in range(max_retries):
            try:
                return func()
            except Exception as e:
                last_error = e
                if attempt < max_retries - 1:
                    delay = base_delay * (2 ** attempt)
                    logger.warning(f"[GoogleTasks] Tentativa {attempt + 1} falhou: {type(e).__name__}. Aguardando {delay}s...")
                    await asyncio.sleep(delay)
                else:
                    logger.error(f"[GoogleTasks] Falha após {max_retries} tentativas: {last_error}")
        raise last_error

        return True

    def _resolve_tasklist_id(self, name: str, service=None) -> str:
        """Traduz um nome de lista para ID. Retorna '@default' se não achar ou se for '@default'."""
        if name == "@default" or not name:
            return "@default"

        svc = service or self.service
        if not svc: return "@default"

        try:
            # Tenta usar cache primeiro
            if name in self.tasklists_cache:
                return self.tasklists_cache[name]

            results = svc.tasklists().list().execute()
            items = results.get('items', [])

            for item in items:
                # Cacheia todos enquanto percorre
                self.tasklists_cache[item['title']] = item['id']
                if item['title'].lower() == name.lower():
                    logger.info(f"[GoogleTasks] Lista '{name}' resolvida para ID: {item['id']}")
                    return item['id']

            # Lista não encontrada, usa o padrão nativo da API
            logger.info(f"[GoogleTasks] Lista '{name}' não encontrada. Usando '@default'.")
        except Exception as e:
            logger.error(f"[GoogleTasks] Erro ao resolver tasklist '{name}': {e}")

        return "@default"

    async def _resolve_id(self, conversation_id: str, item_id: str) -> str:
        """Traduz um índice (1, 2, 3) para o ID real do Tasks se disponível."""
        if not self._cache_repo:
            return item_id
        cached_id = await self._cache_repo.get_value(conversation_id, self.name, item_id)
        if cached_id:
            logger.info(f"[GoogleTasks] ID resolvido: {item_id} -> {cached_id}")
            return cached_id
        return item_id

    async def execute(self, conversation_id: str, user_id: str = "default_user", **kwargs: Any) -> Any:
        from src.memory.user_repo import UserRepository
        repo = UserRepository()
        if not await repo.is_admin(user_id):
            return "Acesso Negado: Esta ferramenta é restrita ao administrador do sistema."
        logger.info(f"[GoogleTasks] Executando com kwargs: {kwargs}")
        if not self._ensure_service():
            return "Erro: Autenticação do Google Tasks não configurada ou token inválido."

        action = kwargs.get("action")
        if not action:
            return "Erro: O parâmetro 'action' é OBRIGATÓRIO (list, create, update ou delete)."

        try:
            if action == "list":
                return await self._list_tasks(kwargs)
            elif action == "list_tasklists":
                return await self._list_tasklists()
            elif action == "create":
                return await self._create_task(kwargs)
            elif action == "update":
                return await self._update_task(kwargs)
            elif action == "delete":
                task_id = kwargs.get("task_id")
                kwargs["task_id"] = await self._resolve_id(conversation_id, task_id) if task_id else None
                return await self._delete_task(kwargs)
            else:
                return f"Erro: Ação '{action}' não reconhecida."
        except Exception as e:
            logger.error(f"[GoogleTasks] Erro na execução ({action}): {str(e)}")
            return f"Erro ao processar operação nas tarefas: {str(e)}"

    async def _list_tasklists(self) -> str:
        """Retorna todas as listas de tarefas disponíveis."""
        try:
            results = await self._retry_with_backoff(
                lambda: self.service.tasklists().list().execute()
            )
            items = results.get('items', [])
            output = ["📋 Suas listas de tarefas:"]
            for i, tl in enumerate(items, 1):
                output.append(f"{i}. **{tl['title']}** (id: `{tl['id']}`)")
            return "\n".join(output)
        except Exception as e:
            logger.error(f"[GoogleTasks] Erro ao listar tasklists: {e}")
            return f"Erro ao listar listas: {e}"

    async def _list_tasks(self, data: dict) -> str:
        name = data.get("tasklist", "@default")
        tasklist_id = self._resolve_tasklist_id(name)

        results = await self._retry_with_backoff(
            lambda: self.service.tasks().list(tasklist=tasklist_id, showCompleted=False).execute()
        )
        tasks = results.get('items', [])

        new_mapping = {str(i): task['id'] for i, task in enumerate(tasks, 1)}
        if self._cache_repo:
            await self._cache_repo.save_mapping(data.get("conversation_id", ""), self.name, new_mapping)

        return {
            "tasklist": name,
            "tasks": [
                {
                    "index": str(i),
                    "id": task["id"],
                    "title": task.get("title", "(Sem título)"),
                    "notes": task.get("notes", "")
                }
                for i, task in enumerate(tasks, 1)
            ]
        }

    async def _create_task(self, data: dict) -> str:
        title = data.get("title")
        if not title:
            return "Erro: 'title' é obrigatório para criar tarefa."

        name = data.get("tasklist", "@default")
        tasklist_id = self._resolve_tasklist_id(name)

        task_body = {
            'title': title,
            'notes': data.get("notes", ""),
            'due': data.get("due") # RFC 3339 format
        }

        task = await self._retry_with_backoff(
            lambda: self.service.tasks().insert(tasklist=tasklist_id, body=task_body).execute()
        )
        return f"✅ Tarefa '{title}' criada com sucesso na lista '{name}'!"

    async def _update_task(self, data: dict) -> str:
        task_id_raw = data.get("task_id")
        name = data.get("tasklist", "@default")
        tasklist_id = self._resolve_tasklist_id(name)

        if not task_id_raw:
            return "Erro: 'task_id' é obrigatório para atualização."

        task_id = await self._resolve_id(data.get("conversation_id", ""), task_id_raw)
        # Fetch current task
        task = await self._retry_with_backoff(
            lambda: self.service.tasks().get(tasklist=tasklist_id, task=task_id).execute()
        )

        if "title" in data: task['title'] = data['title']
        if "notes" in data: task['notes'] = data['notes']
        if "status" in data: task['status'] = data['status'] # 'completed' or 'needsAction'

        await self._retry_with_backoff(
            lambda: self.service.tasks().update(tasklist=tasklist_id, task=task_id, body=task).execute()
        )
        return f"✅ Tarefa atualizada com sucesso na lista '{name}'!"

    async def _delete_task(self, data: dict) -> str:
        task_id = data.get("task_id")
        name = data.get("tasklist", "@default")
        tasklist_id = self._resolve_tasklist_id(name)

        if not task_id:
            return "Erro: 'task_id' é obrigatório para exclusão."

        await self._retry_with_backoff(
            lambda: self.service.tasks().delete(tasklist=tasklist_id, task=task_id).execute()
        )
        return f"🗑️ Tarefa excluída da lista '{name}'."
