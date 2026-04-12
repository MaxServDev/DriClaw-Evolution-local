import logging
import uuid
from typing import Any, Dict, List

from src.memory.db import get_connection

logger = logging.getLogger(__name__)

class KnowledgeRepository:
    """Repositório assíncrono para acessar a tabela knowledge_base (Memória de Longo Prazo)."""

    async def add_knowledge(self, user_id: str, category: str, content: str, metadata: str = "{}") -> str:
        """Adiciona ou atualiza uma regra / preferência. Retorna o ID gerado."""
        conn = await get_connection()
        record_id = str(uuid.uuid4())
        try:
            await conn.execute(
                """
                INSERT INTO knowledge_base (id, user_id, category, content, metadata) 
                VALUES (?, ?, ?, ?, ?)
                """,
                (record_id, user_id, category, content, metadata)
            )
            await conn.commit()
            return record_id
        except Exception as e:
            logger.error(f"[KnowledgeRepo] Erro ao adicionar na knowledge_base para {user_id}: {e}")
            raise e

    async def search_knowledge(self, user_id: str, query: str = "", category: str = "") -> List[Dict[str, Any]]:
        """Busca aprendizados por texto ou categoria, filtrados por usuário."""
        conn = await get_connection()
        sql = "SELECT id, category, content, metadata, created_at FROM knowledge_base WHERE user_id = ?"
        params = [user_id]

        if category:
            sql += " AND category = ?"
            params.append(category)

        if query:
            sql += " AND content LIKE ?"
            params.append(f"%{query}%")

        sql += " ORDER BY created_at DESC"

        async with conn.execute(sql, tuple(params)) as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]

    async def delete_knowledge(self, user_id: str, record_id: str) -> bool:
        """Apaga uma memória específica pelo ID, garantindo que pertence ao usuário."""
        conn = await get_connection()
        try:
            async with conn.execute("DELETE FROM knowledge_base WHERE id = ? AND user_id = ?", (record_id, user_id)) as cursor:
                await conn.commit()
                return cursor.rowcount > 0
        except Exception as e:
            logger.error(f"[KnowledgeRepo] Erro ao deletar {record_id} para {user_id}: {e}")
            return False

    async def list_categories(self, user_id: str) -> List[str]:
        """Retorna todas as categorias únicas de memórias existentes para um usuário."""
        conn = await get_connection()
        async with conn.execute("SELECT DISTINCT category FROM knowledge_base WHERE user_id = ?", (user_id,)) as cursor:
            rows = await cursor.fetchall()
            return [row["category"] for row in rows if row["category"]]
