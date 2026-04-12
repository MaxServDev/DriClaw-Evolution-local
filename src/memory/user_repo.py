import logging
from typing import Any, Dict, List, Optional

from src.memory.db import get_connection

logger = logging.getLogger(__name__)

class UserRepository:
    """Repositório de usuários para autorização e perfil (Admin vs Convidado)."""

    async def get_user(self, search_key: str) -> Optional[Dict[str, Any]]:
        """Busca um usuário pelo número de telefone OU pelo whatsapp_lid.
        Retorna None se não existir.
        """
        conn = await get_connection()
        async with conn.execute(
            "SELECT phone_number, name, whatsapp_lid, is_admin, is_active, created_at FROM users WHERE phone_number = ? OR whatsapp_lid = ?",
            (search_key, search_key)
        ) as cursor:
            row = await cursor.fetchone()
            if row:
                return dict(row)
            return None

    async def is_active(self, phone_number: str) -> bool:
        """Verifica se um número tem permissão de conversar com a Dri."""
        user = await self.get_user(phone_number)
        return bool(user and user.get("is_active", 0) == 1)

    async def is_admin(self, phone_number: str) -> bool:
        """Verifica se um número é o administrador do sistema."""
        user = await self.get_user(phone_number)
        return bool(user and user.get("is_admin", 0) == 1)

    async def create_user(self, phone_number: str, name: str, is_admin: bool = False, is_active: bool = True, whatsapp_lid: Optional[str] = None) -> bool:
        """Cria ou atualiza um usuário."""
        conn = await get_connection()
        try:
            await conn.execute(
                """
                INSERT INTO users (phone_number, name, is_admin, is_active, whatsapp_lid)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(phone_number) DO UPDATE SET
                    name=excluded.name,
                    is_admin=excluded.is_admin,
                    is_active=excluded.is_active,
                    whatsapp_lid=COALESCE(excluded.whatsapp_lid, users.whatsapp_lid)
                """,
                (phone_number, name, 1 if is_admin else 0, 1 if is_active else 0, whatsapp_lid)
            )
            await conn.commit()
            return True
        except Exception as e:
            logger.error(f"[UserRepository] Falha ao criar usuário {phone_number}: {e}")
            return False

    async def get_all_users(self) -> List[Dict[str, Any]]:
        """Busca todos os usuários ativados ou inativos."""
        conn = await get_connection()
        async with conn.execute("SELECT * FROM users ORDER BY created_at DESC") as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]
