"""
src/tools/manage_routines.py — DriClaw
Ferramenta para CRUD na tabela scheduled_routines (alarmes dinâmicos).
"""
import logging

import config
import src.memory.db as db
from src.tools.base_tool import BaseTool

logger = logging.getLogger(__name__)

class ManageRoutinesTool(BaseTool):
    """Ferramenta que permite ao agente criar, listar e apagar rotinas/alarmes diários para o usuário."""

    name = "manage_routines"

    def __init__(self):
        self.interval = config.ROUTINES_POLLING_INTERVAL
        try:
            from src.memory.tool_cache_repo import ToolCacheRepository
            self._cache_repo = ToolCacheRepository()
        except ImportError:
            self._cache_repo = None
        self.description = (
            "GERENCIAR ROTINAS E ALARMES DIÁRIOS. "
            "Use para registrar eventos recorrentes.\n"
            "Argumentos:\n"
            "- action: 'create', 'list' ou 'delete'. "
            "OBRIGATÓRIO.\n"
            "- time_hhmm: Horário HH:MM "
            "(ex: 08:30, 22:00).\n"
            "- command: O comando que acordará você "
            "no horário marcado.\n"
            "- routine_id: O ÍNDICE [index] da rotina "
            "conforme retornado por 'list'. "
            "NÃO use IDs internos."
        )

    async def execute(
        self,
        conversation_id: str,
        user_id: str,
        action: str = "list",
        time_hhmm: str = "",
        command: str = "",
        routine_id: str = ""
    ) -> str | dict:
        """Executa a ação correspondente no banco de rotinas."""
        conn = await db.get_connection()

        async def resolve_id(item_id: str) -> str:
            if not self._cache_repo: return item_id
            cached = await self._cache_repo.get_value(conversation_id, self.name, item_id)
            return cached or item_id

        if action == "create":
            if not time_hhmm or not command:
                return "⚠️ Falha: Para action='create', você deve enviar 'time_hhmm' e 'command'."

            try:
                # Verifica se a rotina já existe para este usuário e horário
                async with conn.execute(
                    "SELECT id FROM scheduled_routines WHERE user_id = ? AND time_hhmm = ? AND command = ?",
                    (user_id, time_hhmm, command)
                ) as cursor:
                    existing = await cursor.fetchone()

                if existing:
                    return f"✅ Aviso: Você já tem essa exata rotina salva para {time_hhmm}. Nenhuma duplicata foi criada."

                await conn.execute(
                    "INSERT INTO scheduled_routines (user_id, time_hhmm, command) VALUES (?, ?, ?)",
                    (user_id, time_hhmm, command)
                )
                await conn.commit()
                logger.info(f"[Routines] Alarme criado: {time_hhmm} -> {command}")
                return f"✅ Sucesso: Rotina salva para rodar todos os dias às {time_hhmm}."
            except Exception as e:
                logger.error(f"[Routines] Erro ao criar: {e}")
                return f"⚠️ Erro ao salvar rotina: {e}"

        elif action == "list":
            async with conn.execute(
                "SELECT id, time_hhmm, command FROM scheduled_routines WHERE user_id = ? ORDER BY time_hhmm ASC",
                (user_id,)
            ) as cursor:
                rows = await cursor.fetchall()

            if not rows:
                return "Você não tem nenhuma rotina agendada."

            new_mapping = {str(i): str(row["id"]) for i, row in enumerate(rows, 1)}
            if self._cache_repo:
                await self._cache_repo.save_mapping(conversation_id, self.name, new_mapping)

            return {
                "count": len(rows),
                "routines": [
                    {"index": str(i), "time": row["time_hhmm"], "command": row["command"]}
                    for i, row in enumerate(rows, 1)
                ]
            }

        elif action == "delete":
            if not routine_id:
                return "⚠️ Falha: Para action='delete', você deve informar o 'routine_id'."

            try:
                res_id = await resolve_id(str(routine_id))
                logger.info(
                    f"[Routines] Delete: input={routine_id} "
                    f"resolved={res_id}"
                )

                # Confirma existência antes de deletar
                async with conn.execute(
                    "SELECT id, time_hhmm, command "
                    "FROM scheduled_routines "
                    "WHERE id = ? AND user_id = ?",
                    (res_id, user_id)
                ) as cursor:
                    row = await cursor.fetchone()

                if not row:
                    return (
                        f"⚠️ Falha: Rotina índice "
                        f"[{routine_id}] não encontrada."
                    )

                deleted_time = row["time_hhmm"]
                deleted_cmd = row["command"][:60]

                await conn.execute(
                    "DELETE FROM scheduled_routines "
                    "WHERE id = ? AND user_id = ?",
                    (res_id, user_id)
                )
                await conn.commit()
                logger.info(
                    f"[Routines] Rotina {res_id} deletada "
                    f"({deleted_time})."
                )

                # Refresh do cache após delete para
                # manter índices sincronizados.
                async with conn.execute(
                    "SELECT id FROM scheduled_routines "
                    "WHERE user_id = ? "
                    "ORDER BY time_hhmm ASC",
                    (user_id,)
                ) as cursor:
                    remaining = await cursor.fetchall()

                if self._cache_repo:
                    new_map = {
                        str(i): str(r["id"])
                        for i, r in enumerate(remaining, 1)
                    }
                    await self._cache_repo.save_mapping(
                        conversation_id, self.name, new_map
                    )

                return (
                    f"✅ Sucesso: Rotina das {deleted_time} "
                    f"cancelada. ({deleted_cmd}...)"
                )
            except Exception as e:
                logger.error(f"[Routines] Erro ao deletar: {e}")
                return f"⚠️ Erro ao deletar rotina: {e}"

        else:
            return f"⚠️ Ação desconhecida: {action}. Use 'create', 'list' ou 'delete'."
