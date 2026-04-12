"""
src/tools/carteira_investimentos/ativos.py — DriClaw
CRUD de ativos da carteira de investimentos.
"""
from typing import Optional

from database.investments_db import db


def cadastrar_ativo(
    user_id: str,
    ticker: str,
    nome: Optional[str] = None,
    tipo: str = "acao",
    moeda: str = "BRL",
) -> dict:
    """Cadastra um novo ativo na carteira do usuário."""
    ticker = ticker.strip().upper()
    with db() as conn:
        existing = conn.execute(
            "SELECT id, ativo FROM ativos WHERE user_id = ? AND ticker = ?",
            (user_id, ticker),
        ).fetchone()

        if existing:
            if existing["ativo"] == 0:
                conn.execute(
                    "UPDATE ativos SET ativo = 1, nome = COALESCE(?, nome), tipo = ? WHERE id = ?",
                    (nome, tipo, existing["id"]),
                )
                return {"status": "sucesso", "mensagem": f"Ativo {ticker} reativado.", "id": existing["id"]}
            return {"status": "erro", "mensagem": f"Ativo {ticker} já existe na sua carteira."}

        cursor = conn.execute(
            "INSERT INTO ativos (user_id, ticker, nome, tipo, moeda) VALUES (?, ?, ?, ?, ?)",
            (user_id, ticker, nome, tipo, moeda),
        )
        return {"status": "sucesso", "id": cursor.lastrowid, "ticker": ticker}


def listar_ativos(
    user_id: str,
    tipo: Optional[str] = None,
) -> dict:
    """Lista ativos cadastrados na carteira do usuário."""
    with db() as conn:
        query = "SELECT id, ticker, nome, tipo, moeda FROM ativos WHERE user_id = ? AND ativo = 1"
        params: list = [user_id]
        if tipo:
            query += " AND LOWER(tipo) = ?"
            params.append(tipo.lower())
        query += " ORDER BY tipo, ticker"
        rows = conn.execute(query, tuple(params)).fetchall()
        return {"ativos": [dict(r) for r in rows]}


def editar_ativo(
    user_id: str,
    ticker: str,
    nome: Optional[str] = None,
    tipo: Optional[str] = None,
) -> dict:
    """Edita dados de um ativo existente."""
    ticker = ticker.strip().upper()
    updates, params = [], []
    if nome is not None:
        updates.append("nome = ?")
        params.append(nome)
    if tipo is not None:
        updates.append("tipo = ?")
        params.append(tipo)
    if not updates:
        return {"status": "erro", "mensagem": "Nenhuma alteração informada."}

    with db() as conn:
        params.extend([user_id, ticker])
        cursor = conn.execute(
            f"UPDATE ativos SET {', '.join(updates)} WHERE user_id = ? AND ticker = ? AND ativo = 1",
            tuple(params),
        )
        if cursor.rowcount > 0:
            return {"status": "sucesso", "mensagem": f"Ativo {ticker} atualizado."}
        return {"status": "erro", "mensagem": f"Ativo {ticker} não encontrado."}


def remover_ativo(
    user_id: str,
    ticker: str,
    apagar_transacoes: bool = False,
) -> dict:
    """Remove um ativo da carteira.

    Se apagar_transacoes=True, exclui permanentemente
    o ativo e todas as suas transações (hard delete).
    Caso contrário, faz soft delete (ativo=0).
    """
    ticker = ticker.strip().upper()
    with db() as conn:
        row = conn.execute(
            "SELECT id FROM ativos WHERE user_id = ? AND ticker = ?",
            (user_id, ticker),
        ).fetchone()
        if not row:
            return {
                "status": "erro",
                "mensagem": f"Ativo {ticker} não encontrado.",
            }
        ativo_id = row["id"]

        if apagar_transacoes:
            del_t = conn.execute(
                "DELETE FROM transacoes_investimento "
                "WHERE user_id = ? AND ativo_id = ?",
                (user_id, ativo_id),
            ).rowcount
            conn.execute(
                "DELETE FROM ativos WHERE id = ? AND user_id = ?",
                (ativo_id, user_id),
            )
            return {
                "status": "sucesso",
                "mensagem": (
                    f"Ativo {ticker} e {del_t} transações "
                    f"excluídos permanentemente."
                ),
            }

        conn.execute(
            "UPDATE ativos SET ativo = 0 WHERE id = ?",
            (ativo_id,),
        )
        return {
            "status": "sucesso",
            "mensagem": f"Ativo {ticker} desativado.",
        }


def limpar_carteira(user_id: str) -> dict:
    """Remove TODOS os ativos e transações do usuário."""
    with db() as conn:
        del_t = conn.execute(
            "DELETE FROM transacoes_investimento "
            "WHERE user_id = ?",
            (user_id,),
        ).rowcount
        del_c = conn.execute(
            "DELETE FROM cotacoes WHERE ticker IN "
            "(SELECT ticker FROM ativos WHERE user_id = ?)",
            (user_id,),
        ).rowcount
        del_a = conn.execute(
            "DELETE FROM ativos WHERE user_id = ?",
            (user_id,),
        ).rowcount
        return {
            "status": "sucesso",
            "mensagem": (
                f"Carteira limpa: {del_a} ativos, "
                f"{del_t} transações e {del_c} cotações "
                f"removidos."
            ),
        }
