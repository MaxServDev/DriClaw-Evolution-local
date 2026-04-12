"""
src/tools/carteira_investimentos/transacoes.py — DriClaw
Registro e consulta de transações de investimentos (compra, venda, proventos).
"""
from typing import Optional

from database.investments_db import db


def _get_or_create_ativo(conn, user_id: str, ticker: str, tipo: str = "acao") -> int:
    """Retorna o ID do ativo, criando-o se não existir."""
    ticker = ticker.strip().upper()
    row = conn.execute(
        "SELECT id FROM ativos WHERE user_id = ? AND ticker = ?",
        (user_id, ticker),
    ).fetchone()
    if row:
        conn.execute(
            "UPDATE ativos SET ativo = 1 WHERE id = ? AND ativo = 0",
            (row["id"],),
        )
        return row["id"]
    cursor = conn.execute(
        "INSERT INTO ativos (user_id, ticker, tipo) VALUES (?, ?, ?)",
        (user_id, ticker, tipo),
    )
    return cursor.lastrowid


def registrar_transacao(
    user_id: str,
    ticker: str,
    tipo: str,
    quantidade: float,
    preco_unitario: float,
    data: str,
    corretora: Optional[str] = None,
    observacao: Optional[str] = None,
    tipo_ativo: str = "acao",
) -> dict:
    """Registra uma transação de investimento."""
    ticker = ticker.strip().upper()
    valor_total = round(abs(quantidade) * abs(preco_unitario), 2)

    with db() as conn:
        ativo_id = _get_or_create_ativo(conn, user_id, ticker, tipo_ativo)
        cursor = conn.execute(
            """INSERT INTO transacoes_investimento
               (user_id, ativo_id, tipo, quantidade, preco_unitario, valor_total, data, corretora, observacao)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (user_id, ativo_id, tipo, abs(quantidade), abs(preco_unitario), valor_total, data, corretora, observacao),
        )
        return {
            "status": "sucesso",
            "id": cursor.lastrowid,
            "ticker": ticker,
            "tipo": tipo,
            "quantidade": abs(quantidade),
            "preco_unitario": abs(preco_unitario),
            "valor_total": valor_total,
        }


def registrar_transacoes_lote(user_id: str, transacoes: list[dict]) -> dict:
    """Registra múltiplas transações de uma vez (ex: importação de extrato)."""
    resultados = []
    for item in transacoes:
        try:
            res = registrar_transacao(
                user_id=user_id,
                ticker=item.get("ticker", ""),
                tipo=item.get("tipo", "compra"),
                quantidade=float(item.get("quantidade", 0)),
                preco_unitario=float(item.get("preco_unitario", 0)),
                data=item.get("data", ""),
                corretora=item.get("corretora"),
                observacao=item.get("observacao"),
                tipo_ativo=item.get("tipo_ativo", "acao"),
            )
            resultados.append({"ticker": item.get("ticker"), "status": "sucesso", "id": res.get("id")})
        except Exception as e:
            resultados.append({"ticker": item.get("ticker"), "status": "erro", "erro": str(e)})
    return {"status": "lote_concluido", "resultados": resultados}


def listar_transacoes(
    user_id: str,
    ticker: Optional[str] = None,
    tipo: Optional[str] = None,
    data_inicio: Optional[str] = None,
    data_fim: Optional[str] = None,
) -> dict:
    """Lista transações com filtros opcionais."""
    with db() as conn:
        query = """
            SELECT t.id, a.ticker, t.tipo, t.quantidade, t.preco_unitario,
                   t.valor_total, t.data, t.corretora, t.observacao
            FROM transacoes_investimento t
            JOIN ativos a ON t.ativo_id = a.id
            WHERE t.user_id = ?
        """
        params: list = [user_id]

        if ticker:
            query += " AND UPPER(a.ticker) = ?"
            params.append(ticker.strip().upper())
        if tipo:
            query += " AND t.tipo = ?"
            params.append(tipo)
        if data_inicio:
            query += " AND t.data >= ?"
            params.append(data_inicio)
        if data_fim:
            query += " AND t.data <= ?"
            params.append(data_fim)

        query += " ORDER BY t.data DESC"
        rows = conn.execute(query, tuple(params)).fetchall()
        return {"transacoes": [dict(r) for r in rows]}


def excluir_transacao(user_id: str, id: int) -> dict:
    """Remove uma transação por ID."""
    id = int(id)
    with db() as conn:
        cursor = conn.execute(
            "DELETE FROM transacoes_investimento WHERE id = ? AND user_id = ?",
            (id, user_id),
        )
        if cursor.rowcount > 0:
            return {"status": "sucesso", "mensagem": f"Transação #{id} excluída."}
        return {"status": "erro", "mensagem": f"Transação #{id} não encontrada ou acesso negado."}
