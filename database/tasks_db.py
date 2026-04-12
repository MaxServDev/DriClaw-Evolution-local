import sqlite3
from contextlib import contextmanager
from typing import Generator
import os

# Determina o caminho amigável para o DB de tarefas
DB_NAME = "tasks.db"
DB_PATH = os.path.join(os.path.dirname(__file__), DB_NAME)

def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    # Enable WAL mode for better concurrency
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn

@contextmanager
def db() -> Generator[sqlite3.Connection, None, None]:
    """Context manager para gerenciar transações."""
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def init_db() -> None:
    """Cria a tabela de tarefas se não existir."""
    with db() as conn:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                description TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('pending', 'completed', 'cancelled')) DEFAULT 'pending',
                created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            );
        ''')

if __name__ == '__main__':
    # Roda isso no setup inicial ou boot
    init_db()
    print("Database `tasks.db` inicializado com sucesso.")
