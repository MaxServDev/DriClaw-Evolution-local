"""
src/tools/google_calendar.py — DriClaw
Ferramenta para operações de CRUD no Google Calendar API.
"""
import asyncio
import logging
import os
from datetime import datetime, timedelta
from typing import Any, Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

import config
from src.tools.base_tool import BaseTool

logger = logging.getLogger(__name__)

class GoogleCalendarTool(BaseTool):
    """Tool para integração com Google Calendar via Calendar API v3."""

    name = "google_calendar"
    description = (
        "Gerencia eventos na agenda do Google. Operações (action): 'list', 'list_calendars', 'create', 'update', 'delete'.\n"
        "- 'list': Retorna lista de eventos. Argumentos: 'time_min', 'time_max', 'calendar_id' (opcional, padrão: agenda principal do usuário).\n"
        "- 'list_calendars': Lista TODAS as agendas disponíveis (nome e id). Use para descobrir o ID de uma agenda específica (ex: Aniversários).\n"
        "- 'create': Cria um evento. Argumentos: 'summary', 'start_time', 'end_time', 'description', 'location'.\n"
        "- 'update': Atualiza evento. Requer 'event_id'.\n"
        "- 'delete': Remove evento. Requer 'event_id'.\n"
        "OBSERVAÇÃO: Esta ferramenta retorna DADOS BRUTOS (JSON). Use as instruções da sua Skill para formatar a resposta final ao usuário."
    )

    def __init__(self):
        self.service = None
        self.calendar_id = "primary"  # Padrão nativo da API v3.2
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
                    logger.info("[GoogleCalendar] Renovando token expirado...")
                    creds.refresh(Request())
                    with open(token_path, 'w') as token:
                        token.write(creds.to_json())
            except Exception as e:
                logger.error(f"[GoogleCalendar] Erro ao renovar token: {e}")
                creds = None

        if not creds:
            logger.warning("[GoogleCalendar] Nenhuma credencial válida encontrada.")
            return False

        if not self.service:
            try:
                self.service = build('calendar', 'v3', credentials=creds)
                logger.info("[GoogleCalendar] Serviço inicializado. Usando calendarId='primary' por padrão.")
            except Exception as e:
                logger.error(f"[GoogleCalendar] Falha ao construir serviço: {e}")
                return False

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
                    logger.warning(f"[GoogleCalendar] Tentativa {attempt + 1} falhou: {type(e).__name__}. Aguardando {delay}s...")
                    await asyncio.sleep(delay)
                else:
                    logger.error(f"[GoogleCalendar] Falha após {max_retries} tentativas: {last_error}")
        raise last_error

    async def _resolve_id(self, conversation_id: str, item_id: str) -> str:
        """Traduz um índice (1, 2, 3) para o ID real do Calendar via Cache."""
        if not self._cache_repo:
            return item_id
        cached_id = await self._cache_repo.get_value(conversation_id, self.name, item_id)
        if cached_id:
            logger.info(f"[GoogleCalendar] ID resolvido do DB: {item_id} -> {cached_id}")
            return cached_id
        return item_id

    async def execute(self, conversation_id: str, user_id: str = "default_user", **kwargs: Any) -> Any:
        from src.memory.user_repo import UserRepository
        repo = UserRepository()
        if not await repo.is_admin(user_id):
            return "Acesso Negado: Esta ferramenta é restrita ao administrador do sistema."
        logger.info(f"[GoogleCalendar] Execute chamado com: {kwargs} | conv={conversation_id}")
        if not self._ensure_service():
            return {"error": "Autenticação do Google Calendar falhou."}

        action = kwargs.get("action")
        if not action:
            return {"error": "Parâmetro 'action' é obrigatório."}

        try:
            if action == "list":
                return await self._list_events(conversation_id, kwargs)
            elif action == "list_calendars":
                return await self._list_calendars()
            elif action == "create":
                return await self._create_event(kwargs)
            elif action == "update":
                event_id = kwargs.get("event_id", "")
                kwargs["event_id"] = await self._resolve_id(conversation_id, event_id)
                return await self._update_event(kwargs)
            elif action == "delete":
                event_id = kwargs.get("event_id", "")
                return await self._delete_event(await self._resolve_id(conversation_id, event_id))
            else:
                return {"error": f"Ação '{action}' não reconhecida."}
        except Exception as e:
            logger.error(f"[GoogleCalendar] Erro na execução ({action}): {str(e)}")
            return {"error": str(e)}

    async def _list_events(self, conversation_id: str, data: dict) -> dict:
        if not self.service:
            return {"error": "Serviço Agenda não disponível."}
        now = datetime.utcnow().isoformat() + 'Z'
        time_min = data.get("time_min", now)

        if not data.get("time_max"):
            future = datetime.utcnow() + timedelta(days=7)
            time_max = future.isoformat() + 'Z'
        else:
            time_max = data.get("time_max")

        # Permite sobrescrever a agenda consultada (ex: Aniversários)
        calendar_id_to_use = data.get("calendar_id", self.calendar_id)

        events_result = await self._retry_with_backoff(
            lambda: self.service.events().list(
                calendarId=calendar_id_to_use,
                timeMin=time_min,
                timeMax=time_max,
                maxResults=15,
                singleEvents=True,
                orderBy='startTime'
            ).execute()
        )

        events_raw = events_result.get('items', [])
        logger.info(f"[GoogleCalendar] Eventos encontrados para {calendar_id_to_use}: {len(events_raw)}")
        new_mapping = {}
        event_list = []

        for i, event in enumerate(events_raw, 1):
            idx_str = str(i)
            new_mapping[idx_str] = event['id']

            event_list.append({
                "index": idx_str,
                "summary": event.get('summary', '(Sem título)'),
                "start": event['start'].get('dateTime', event['start'].get('date')),
                "end": event['end'].get('dateTime', event['end'].get('date')),
                "location": event.get('location', ''),
                "description": event.get('description', '')
            })

        if self._cache_repo:
            await self._cache_repo.save_mapping(conversation_id, self.name, new_mapping)

        return {
            "calendar_id": calendar_id_to_use,
            "count": len(event_list),
            "events": event_list,
            "time_range": {"min": time_min, "max": time_max}
        }

    async def _list_calendars(self) -> dict:
        """Retorna todas as agendas disponíveis na conta do usuário."""
        if not self.service:
            return {"error": "Serviço Agenda não disponível."}
        try:
            calendar_list = await self._retry_with_backoff(
                lambda: self.service.calendarList().list().execute()
            )
            items = calendar_list.get('items', [])
            calendars = [
                {
                    "name": c.get("summary", "(Sem nome)"),
                    "id": c.get("id", ""),
                    "primary": c.get("primary", False)
                }
                for c in items
            ]
            logger.info(f"[GoogleCalendar] Agendas listadas: {len(calendars)}")
            return {"count": len(calendars), "calendars": calendars}
        except Exception as e:
            logger.error(f"[GoogleCalendar] Erro ao listar agendas: {e}")
            return {"error": str(e)}

    async def _create_event(self, data: dict) -> dict:
        if not self.service:
            return {"error": "Serviço Agenda não disponível."}
        summary = data.get("summary")
        start_time = data.get("start_time")
        end_time = data.get("end_time")
        # Permite override da agenda
        cal_id = data.get("calendar_id", self.calendar_id)

        if not all([summary, start_time, end_time]):
            return {"error": "Campos summary, start_time e end_time são obrigatórios."}

        logger.info(f"[GoogleCalendar] Criando evento '{summary}' em {cal_id} ({start_time} até {end_time})")

        event_body = {
            'summary': summary,
            'location': data.get("location", ""),
            'description': data.get("description", ""),
            'start': {'dateTime': start_time, 'timeZone': 'America/Sao_Paulo'},
            'end': {'dateTime': end_time, 'timeZone': 'America/Sao_Paulo'},
        }

        created = await self._retry_with_backoff(
            lambda: self.service.events().insert(calendarId=cal_id, body=event_body).execute()
        )
        return {"status": "success", "event": created}

    async def _update_event(self, data: dict) -> dict:
        if not self.service:
            return {"error": "Serviço Agenda não disponível."}
        event_id = data.get("event_id")
        cal_id = data.get("calendar_id", self.calendar_id)
        if not event_id:
            return {"error": "'event_id' é obrigatório."}

        event = await self._retry_with_backoff(
            lambda: self.service.events().get(calendarId=cal_id, eventId=event_id).execute()
        )

        if "summary" in data: event['summary'] = data['summary']
        if "location" in data: event['location'] = data['location']
        if "description" in data: event['description'] = data['description']
        if "start_time" in data: event['start'] = {'dateTime': data['start_time'], 'timeZone': 'America/Sao_Paulo'}
        if "end_time" in data: event['end'] = {'dateTime': data['end_time'], 'timeZone': 'America/Sao_Paulo'}

        updated = await self._retry_with_backoff(
            lambda: self.service.events().update(calendarId=cal_id, eventId=event_id, body=event).execute()
        )
        return {"status": "success", "event": updated}

    async def _delete_event(self, event_id: str, calendar_id: Optional[str] = None) -> dict:
        if not self.service:
            return {"error": "Serviço Agenda não disponível."}
        cal_id = calendar_id or self.calendar_id
        await self._retry_with_backoff(
            lambda: self.service.events().delete(calendarId=cal_id, eventId=event_id).execute()
        )
        return {"status": "success", "action": "delete", "event_id": event_id, "calendar_id": cal_id}
