from typing import Any, Dict, List, Optional

from database.tasks_db import db


def create_task(user_id: str, description: str) -> Dict[str, Any]:
    """Cria uma nova tarefa para o usuário."""
    with db() as conn:
        cursor = conn.execute(
            "INSERT INTO tasks (user_id, description) VALUES (?, ?)",
            (user_id, description)
        )
        return {
            "status": "success",
            "id": cursor.lastrowid,
            "description": description,
            "task_status": "pending"
        }

def list_tasks(user_id: str, status: Optional[str] = None) -> List[Dict[str, Any]]:
    """Lista as tarefas do usuário, opcionalmente filtrando por status."""
    query = "SELECT id, description, status, created_at FROM tasks WHERE user_id = ?"
    params = [user_id]

    if status:
        query += " AND status = ?"
        params.append(status)

    query += " ORDER BY created_at DESC"

    with db() as conn:
        cursor = conn.execute(query, params)
        rows = cursor.fetchall()
        return [dict(row) for row in rows]

def update_task(user_id: str, task_id: int, status: Optional[str] = None, description: Optional[str] = None) -> Dict[str, Any]:
    """Atualiza o status ou a descrição de uma tarefa existente."""
    updates = []
    params: List[Any] = []

    if status:

        updates.append("status = ?")
        params.append(status)

    if description:
        updates.append("description = ?")
        params.append(description)

    if not updates:
        return {"status": "error", "message": "Nenhuma alteração fornecida."}

    updates.append("updated_at = (datetime('now', 'localtime'))")
    query = f"UPDATE tasks SET {', '.join(updates)} WHERE id = ? AND user_id = ?"
    params.extend([task_id, user_id])

    with db() as conn:
        cursor = conn.execute(query, params)
        if cursor.rowcount == 0:
            return {"status": "error", "message": "Tarefa não encontrada ou sem permissão."}
        return {"status": "success", "id": task_id}

def delete_task(user_id: str, task_id: int) -> Dict[str, Any]:
    """Remove uma tarefa do banco de dados."""
    with db() as conn:
        cursor = conn.execute("DELETE FROM tasks WHERE id = ? AND user_id = ?", (task_id, user_id))
        if cursor.rowcount == 0:
            return {"status": "error", "message": "Tarefa não encontrada ou sem permissão."}
        return {"status": "success", "id": task_id, "message": "Tarefa removida."}
