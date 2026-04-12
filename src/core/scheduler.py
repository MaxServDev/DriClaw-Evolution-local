"""
src/core/scheduler.py — DriClaw
Despertador dinâmico: faz polling na tabela `scheduled_routines` a cada X min
e injeta o comando no AgentController via asyncio Task.

CORREÇÃO (25/03/2026): Notificações de rotinas são agora salvas na tabela
`messages` via MessageRepository para que fiquem no histórico conversacional.
"""
import asyncio
import logging
from datetime import datetime, timedelta

import pytz

import config
import src.memory.db as db
from src.interface.whatsapp_input import ParsedMessage
from src.memory.conversation_repo import ConversationRepository
from src.memory.message_repo import MessageRepository

logger = logging.getLogger(__name__)

class DynamicScheduler:
    def __init__(self, controller):
        self._controller = controller
        self._conv_repo = ConversationRepository()
        self._msg_repo = MessageRepository()
        self._running = False
        self._task = None
        self._timezone = pytz.timezone(config.TIMEZONE)

    async def _poll_database_task(self):
        """Loop de varredura do BD (Polling fixo de 1 minuto)."""
        # Sempre pollamos a cada 1 minuto para não perder janelas

        while self._running:
            now = datetime.now(self._timezone)
            current_date = now.strftime('%Y-%m-%d')
            current_time_hhmm = now.strftime('%H:%M')

            logger.debug(f"[Scheduler] Polling efetuado ({current_time_hhmm}).")

            try:
                conn = await db.get_connection()
                # Seleciona rotinas com tolerância de 2 min (sem catch-up total).
                # Ex: se agora é 08:03, dispara rotinas de 08:01–08:03.
                tolerance_min = (now - timedelta(minutes=2)).strftime('%H:%M')
                query = (
                    "SELECT id, user_id, command, last_run FROM scheduled_routines "
                    "WHERE time_hhmm >= ? AND time_hhmm <= ? "
                    "AND (last_run IS NULL OR last_run < ?)"
                )
                async with conn.execute(
                    query,
                    (tolerance_min, current_time_hhmm, current_date)
                ) as cursor:
                    rows = await cursor.fetchall()

                for row in rows:
                    rid = row["id"]
                    user_id = row["user_id"]
                    command = row["command"]

                    msg_log = (
                        f"[Scheduler] GATILHO DISPARADO (ID {rid}): "
                        f"user={user_id} cmd='{command}'"
                    )
                    logger.info(msg_log)

                    # 1. Atualiza o last_run IMEDIATAMENTE para evitar re-disparos em caso de erro
                    await conn.execute(
                        "UPDATE scheduled_routines SET last_run = ? WHERE id = ?",
                        (current_date, rid)
                    )
                    await conn.commit()

                    # 2. (Removido) Notificação na tabela messages era redundante
                    # e causava vazamento de prompt em rotinas concorrentes.

                    # 3. Prepara a injeção da mensagem
                    # Importante: AgentController EXIGE remote_jid para enviar a resposta
                    msg = ParsedMessage(
                        user_id=user_id,
                        remote_jid=f"{user_id}@s.whatsapp.net",
                        text=f"[ACIONAMENTO AUTOMÁTICO] {command}",
                        respond_as_audio=False
                    )

                    # 4. Processa a rotina em uma task paralela
                    asyncio.create_task(self._safe_handle(msg))

            except Exception as e:
                logger.error(f"[Scheduler] Erro no polling de rotinas: {e}", exc_info=True)

            # Sincroniza com o início do próximo minuto
            now_after = datetime.now(self._timezone)
            wait_time = 60 - now_after.second - (now_after.microsecond / 1_000_000.0)
            if wait_time < 0.5:
                wait_time += 60  # Garante que não repita o mesmo segundo

            await asyncio.sleep(wait_time)

    async def _safe_handle(self, msg: ParsedMessage):
        """Processa a mensagem injetada com segurança."""
        try:
            await self._controller.handle(msg)
        except Exception as e:
            logger.error(f"[Scheduler] Falha na execução da rotina: {e}")

    async def _skip_missed_routines(self):
        """Marca rotinas passadas como já executadas hoje para não disparar catch-up."""
        now = datetime.now(self._timezone)
        current_date = now.strftime('%Y-%m-%d')
        current_time_hhmm = now.strftime('%H:%M')
        try:
            conn = await db.get_connection()
            # Ignora rotinas com mais de 2 min de atraso
            tolerance_min = (now - timedelta(minutes=2)).strftime('%H:%M')
            # Ao redor da meia-noite, a janela de tolerância cruza o dia anterior
            # (ex: 00:00 -> 23:58). Nesse caso, não existe rotina "atrasada"
            # do dia atual para marcar como executada.
            if tolerance_min > current_time_hhmm:
                logger.info(
                    "[Scheduler] Startup próximo da meia-noite. "
                    "Nenhuma rotina anterior do dia para ignorar."
                )
                return

            result = await conn.execute(
                "UPDATE scheduled_routines SET last_run = ? "
                "WHERE time_hhmm < ? AND (last_run IS NULL OR last_run < ?)",
                (current_date, tolerance_min, current_date)
            )
            await conn.commit()
            if result.rowcount > 0:
                logger.info(
                    f"[Scheduler] {result.rowcount} rotina(s) passada(s) ignorada(s) no startup "
                    f"(antes de {current_time_hhmm})."
                )
        except Exception as e:
            logger.error(f"[Scheduler] Erro ao ignorar rotinas passadas: {e}")

    def start(self):
        """Inicia o loop do scheduler."""
        if self._running:
            return

        self._running = True
        self._task = asyncio.create_task(self._start_with_skip())

        polling_msg = (
            f"[Scheduler] Motor Dinâmico (Pure Asyncio) ativado "
            f"(Polling: {config.ROUTINES_POLLING_INTERVAL} min)."
        )
        logger.info(polling_msg)

    async def _start_with_skip(self):
        """Ignora rotinas passadas e depois inicia o polling normal."""
        await self._skip_missed_routines()
        await self._poll_database_task()

    async def shutdown(self):
        """Para o scheduler."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("[Scheduler] Desligado com sucesso.")
