"""
database/investments_db.py — DriClaw
Schema e context manager para o banco de carteira de investimentos.
"""
import os
import sqlite3
from contextlib import contextmanager
from typing import Generator

DB_NAME = "investments.db"
DB_PATH = os.path.join(os.path.dirname(__file__), DB_NAME)


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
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
    """Cria tabelas do módulo de carteira de investimentos."""
    with db() as conn:
        # Ativos cadastrados na carteira
        conn.execute('''
            CREATE TABLE IF NOT EXISTS ativos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                ticker TEXT NOT NULL,
                nome TEXT,
                tipo TEXT NOT NULL DEFAULT 'acao',
                moeda TEXT NOT NULL DEFAULT 'BRL',
                ativo INTEGER NOT NULL DEFAULT 1,
                criado_em TEXT NOT NULL DEFAULT (datetime('now','localtime')),
                UNIQUE(user_id, ticker)
            );
        ''')

        # Transações (compra, venda, dividendo, JCP, amortização, etc.)
        conn.execute('''
            CREATE TABLE IF NOT EXISTS transacoes_investimento (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                ativo_id INTEGER NOT NULL REFERENCES ativos(id),
                tipo TEXT NOT NULL CHECK(tipo IN (
                    'compra', 'venda', 'dividendo', 'jcp',
                    'rendimento', 'amortizacao', 'bonificacao', 'desdobramento',
                    'taxa', 'imposto'
                )),
                quantidade REAL NOT NULL DEFAULT 0,
                preco_unitario REAL NOT NULL DEFAULT 0,
                valor_total REAL NOT NULL DEFAULT 0,
                data TEXT NOT NULL,
                corretora TEXT,
                observacao TEXT,
                criado_em TEXT NOT NULL DEFAULT (datetime('now','localtime'))
            );
        ''')

        # Cotações históricas / cache de preços atuais
        conn.execute('''
            CREATE TABLE IF NOT EXISTS cotacoes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticker TEXT NOT NULL,
                preco REAL NOT NULL,
                data TEXT NOT NULL,
                fonte TEXT,
                criado_em TEXT NOT NULL DEFAULT (datetime('now','localtime')),
                UNIQUE(ticker, data)
            );
        ''')

        # Índices para queries frequentes
        conn.execute('''
            CREATE INDEX IF NOT EXISTS idx_transacoes_user
            ON transacoes_investimento(user_id, ativo_id, data);
        ''')
        conn.execute('''
            CREATE INDEX IF NOT EXISTS idx_ativos_user
            ON ativos(user_id, ticker);
        ''')


if __name__ == '__main__':
    init_db()
    print(f"Database `{DB_NAME}` inicializado com sucesso.")
