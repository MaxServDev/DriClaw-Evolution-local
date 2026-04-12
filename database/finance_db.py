import sqlite3
from contextlib import contextmanager
from typing import Generator
import os
import logging


logger = logging.getLogger(__name__)

# Determina o caminho amig├ível para o DB de finan├ºas
DB_NAME = "finances.db"
DB_PATH = os.path.join(os.path.dirname(__file__), DB_NAME)

def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    # Enable WAL mode for better concurrency and foreign keys
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn

@contextmanager
def db() -> Generator[sqlite3.Connection, None, None]:
    """Context manager para gerenciar transa├º├Áes."""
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
    """Cria tabelas base e insere as default categories e contas"""
    with db() as conn:
        # Accounts
        conn.execute('''
            CREATE TABLE IF NOT EXISTS contas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                nome TEXT NOT NULL,
                tipo TEXT NOT NULL DEFAULT 'corrente',
                banco TEXT,
                saldo_ini REAL NOT NULL DEFAULT 0,
                ativo INTEGER NOT NULL DEFAULT 1,
                criado_em TEXT NOT NULL DEFAULT (datetime('now','localtime'))
            );
        ''')
        
        # Categories
        conn.execute('''
            CREATE TABLE IF NOT EXISTS categorias (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                nome TEXT NOT NULL,
                tipo TEXT NOT NULL CHECK(tipo IN ('receita','despesa')),
                ativo INTEGER NOT NULL DEFAULT 1
            );
        ''')
        
        # Budgets
        conn.execute('''
            CREATE TABLE IF NOT EXISTS orcamentos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                categoria_id INTEGER NOT NULL REFERENCES categorias(id),
                mes TEXT NOT NULL,
                valor REAL NOT NULL,
                UNIQUE(categoria_id, mes, user_id)
            );
        ''')
        
        # Transactions (Adicionado 'status' para contemplar 'conta a pagar')
        conn.execute('''
            CREATE TABLE IF NOT EXISTS lancamentos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                descricao TEXT NOT NULL,
                valor REAL NOT NULL,
                tipo TEXT NOT NULL CHECK(tipo IN ('receita','despesa')),
                status TEXT NOT NULL CHECK(status IN ('pago', 'pendente', 'cancelado')) DEFAULT 'pago',
                categoria_id INTEGER REFERENCES categorias(id),
                conta_id INTEGER REFERENCES contas(id),
                data TEXT NOT NULL,
                data_pagamento TEXT,
                observacao TEXT,
                criado_em TEXT NOT NULL DEFAULT (datetime('now','localtime'))
            );
        ''')

        # Migração: adiciona coluna data_pagamento se não existir (bancos já criados)
        try:
            conn.execute("ALTER TABLE lancamentos ADD COLUMN data_pagamento TEXT")
        except sqlite3.OperationalError:
            pass  # coluna já existe
        
        # Transferencias
        conn.execute('''
            CREATE TABLE IF NOT EXISTS transferencias (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                conta_origem_id INTEGER NOT NULL REFERENCES contas(id),
                conta_dest_id INTEGER NOT NULL REFERENCES contas(id),
                valor REAL NOT NULL,
                data TEXT NOT NULL,
                observacao TEXT,
                criado_em TEXT NOT NULL DEFAULT (datetime('now','localtime'))
            );
        ''')
        
        # INSERTS BASE - Se n├úo houver nada inserido (Será atrelado ao usuário admin por padrão na inicialização do DB, mas não no nível de app)
        # Conta Base
        conn.execute('''
            INSERT INTO contas (user_id, nome, tipo) 
            SELECT 'admin', 'Conta Corrente Principal', 'corrente'
            WHERE NOT EXISTS (SELECT 1 FROM contas WHERE user_id='admin' AND nome='Conta Corrente Principal')
        ''')
        
        # Categorias de Despesas Base
        for cat in ['Alimentação', 'Transporte', 'Moradia', 'Saúde', 'Lazer', 'Outros']:
            conn.execute("INSERT INTO categorias (user_id, nome, tipo) SELECT 'admin', ?, 'despesa' WHERE NOT EXISTS (SELECT 1 FROM categorias WHERE user_id='admin' AND nome=?)", (cat, cat))
            
        # Categorias de Receitas Base
        for cat in ['Salário', 'Rendimentos', 'Vendas', 'Cashback']:
            conn.execute("INSERT INTO categorias (user_id, nome, tipo) SELECT 'admin', ?, 'receita' WHERE NOT EXISTS (SELECT 1 FROM categorias WHERE user_id='admin' AND nome=?)", (cat, cat))

        _migrate_categorias_unique_constraint(conn)
        _repair_fk_targets_after_categorias_migration(conn)


def _migrate_categorias_unique_constraint(conn: sqlite3.Connection) -> None:
    """Garante unicidade de categorias por (user_id, nome, tipo).

    Bancos legados podem ter UNIQUE(user_id, nome), o que impede
    usar o mesmo nome de categoria para receita e despesa.
    """
    try:
        indexes = conn.execute("PRAGMA index_list(categorias)").fetchall()
        legacy_unique = None

        for idx in indexes:
            if idx["unique"] != 1:
                continue
            idx_name = idx["name"]
            cols = conn.execute(
                f"PRAGMA index_info('{idx_name}')"
            ).fetchall()
            col_names = [c["name"] for c in cols]
            if col_names == ["user_id", "nome"]:
                legacy_unique = idx_name
                break

        if not legacy_unique:
            return

        # PRAGMA foreign_keys só altera fora de transação ativa.
        conn.commit()
        conn.execute("PRAGMA foreign_keys=OFF")
        conn.commit()

        conn.execute("DROP TABLE IF EXISTS categorias_new")
        conn.execute("DROP TABLE IF EXISTS categorias_legacy")

        conn.execute(
            """
            CREATE TABLE categorias_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                nome TEXT NOT NULL,
                tipo TEXT NOT NULL CHECK(tipo IN ('receita','despesa')),
                ativo INTEGER NOT NULL DEFAULT 1,
                UNIQUE(user_id, nome, tipo)
            )
            """
        )

        conn.execute(
            """
            INSERT OR IGNORE INTO categorias_new (id, user_id, nome, tipo, ativo)
            SELECT id, user_id, nome, tipo, ativo FROM categorias
            """
        )

        conn.execute("DROP TABLE categorias")
        conn.execute("ALTER TABLE categorias_new RENAME TO categorias")

        conn.execute("PRAGMA foreign_keys=ON")
        conn.commit()
    except Exception as exc:
        # Segurança operacional: nunca quebrar boot por migração legada.
        conn.execute("PRAGMA foreign_keys=ON")
        logger.warning(
            "[finance_db] Migração de unique em categorias não aplicada: %s",
            exc,
        )


def _repair_fk_targets_after_categorias_migration(
    conn: sqlite3.Connection,
) -> None:
    """Repara FKs que possam ter ficado apontando para categorias_legacy."""
    try:
        row_l = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='lancamentos'"
        ).fetchone()
        row_o = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='orcamentos'"
        ).fetchone()

        sql_l = (row_l["sql"] or "") if row_l else ""
        sql_o = (row_o["sql"] or "") if row_o else ""

        needs_repair = (
            "categorias_legacy" in sql_l
            or "categorias_legacy" in sql_o
        )
        if not needs_repair:
            return

        conn.commit()
        conn.execute("PRAGMA foreign_keys=OFF")
        conn.commit()

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS lancamentos_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                descricao TEXT NOT NULL,
                valor REAL NOT NULL,
                tipo TEXT NOT NULL CHECK(tipo IN ('receita','despesa')),
                status TEXT NOT NULL
                    CHECK(status IN ('pago', 'pendente', 'cancelado'))
                    DEFAULT 'pago',
                categoria_id INTEGER REFERENCES categorias(id),
                conta_id INTEGER REFERENCES contas(id),
                data TEXT NOT NULL,
                data_pagamento TEXT,
                observacao TEXT,
                criado_em TEXT NOT NULL
                    DEFAULT (datetime('now','localtime'))
            )
            """
        )

        conn.execute(
            """
            INSERT INTO lancamentos_new (
                id, user_id, descricao, valor, tipo, status,
                categoria_id, conta_id, data, data_pagamento,
                observacao, criado_em
            )
            SELECT
                id, user_id, descricao, valor, tipo, status,
                categoria_id, conta_id, data, data_pagamento,
                observacao, criado_em
            FROM lancamentos
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS orcamentos_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                categoria_id INTEGER NOT NULL REFERENCES categorias(id),
                mes TEXT NOT NULL,
                valor REAL NOT NULL,
                UNIQUE(categoria_id, mes, user_id)
            )
            """
        )

        conn.execute(
            """
            INSERT INTO orcamentos_new (id, user_id, categoria_id, mes, valor)
            SELECT id, user_id, categoria_id, mes, valor FROM orcamentos
            """
        )

        conn.execute("DROP TABLE lancamentos")
        conn.execute("ALTER TABLE lancamentos_new RENAME TO lancamentos")
        conn.execute("DROP TABLE orcamentos")
        conn.execute("ALTER TABLE orcamentos_new RENAME TO orcamentos")

        conn.execute("DROP TABLE IF EXISTS categorias_legacy")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.commit()
    except Exception as exc:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.commit()
        logger.warning(
            "[finance_db] Reparo de FKs de categorias não aplicado: %s",
            exc,
        )

if __name__ == '__main__':
    # Roda isso no setup inicial ou boot
    init_db()
    print("Database `finances.db` inicializado com sucesso.")
