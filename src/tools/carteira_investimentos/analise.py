"""
src/tools/carteira_investimentos/analise.py — DriClaw
Análise de carteira: posição consolidada, rentabilidade vs benchmarks, proventos.
"""
from typing import Optional

from database.investments_db import db


def posicao_carteira(user_id: str) -> dict:
    """Retorna a posição consolidada de todos os ativos na carteira.

    Para cada ativo calcula:
    - Quantidade total (compras - vendas)
    - Preço médio de compra
    - Custo total investido
    - Total de proventos recebidos (dividendos + JCP + rendimentos)
    """
    with db() as conn:
        ativos = conn.execute(
            "SELECT id, ticker, nome, tipo, moeda FROM ativos WHERE user_id = ? AND ativo = 1 ORDER BY tipo, ticker",
            (user_id,),
        ).fetchall()

        posicoes = []
        for ativo in ativos:
            ativo_id = ativo["id"]

            # Compras: soma quantidade e custo
            compras = conn.execute(
                """SELECT COALESCE(SUM(quantidade), 0) AS qtd,
                          COALESCE(SUM(valor_total), 0) AS custo
                   FROM transacoes_investimento
                   WHERE user_id = ? AND ativo_id = ? AND tipo = 'compra'""",
                (user_id, ativo_id),
            ).fetchone()

            # Vendas: soma quantidade e receita
            vendas = conn.execute(
                """SELECT COALESCE(SUM(quantidade), 0) AS qtd,
                          COALESCE(SUM(valor_total), 0) AS receita
                   FROM transacoes_investimento
                   WHERE user_id = ? AND ativo_id = ? AND tipo = 'venda'""",
                (user_id, ativo_id),
            ).fetchone()

            # Proventos totais
            proventos = conn.execute(
                """SELECT COALESCE(SUM(valor_total), 0) AS total
                   FROM transacoes_investimento
                   WHERE user_id = ? AND ativo_id = ?
                     AND tipo IN ('dividendo', 'jcp', 'rendimento', 'amortizacao')""",
                (user_id, ativo_id),
            ).fetchone()

            # Taxas e impostos
            custos = conn.execute(
                """SELECT COALESCE(SUM(valor_total), 0) AS total
                   FROM transacoes_investimento
                   WHERE user_id = ? AND ativo_id = ?
                     AND tipo IN ('taxa', 'imposto')""",
                (user_id, ativo_id),
            ).fetchone()

            qtd_atual = compras["qtd"] - vendas["qtd"]
            custo_compras = compras["custo"]
            receita_vendas = vendas["receita"]
            preco_medio = round(custo_compras / compras["qtd"], 4) if compras["qtd"] > 0 else 0
            custo_posicao = round(preco_medio * qtd_atual, 2) if qtd_atual > 0 else 0

            # Última cotação registrada (cache)
            cot = conn.execute(
                "SELECT preco, data FROM cotacoes WHERE ticker = ? ORDER BY data DESC LIMIT 1",
                (ativo["ticker"],),
            ).fetchone()

            cotacao_atual = cot["preco"] if cot else None
            data_cotacao = cot["data"] if cot else None
            valor_mercado = round(qtd_atual * cotacao_atual, 2) if (cotacao_atual and qtd_atual > 0) else None
            lucro_posicao = round(valor_mercado - custo_posicao, 2) if valor_mercado is not None else None
            rentab_pct = round((lucro_posicao / custo_posicao) * 100, 2) if (lucro_posicao is not None and custo_posicao > 0) else None

            if qtd_atual > 0 or proventos["total"] > 0:
                posicoes.append({
                    "ticker": ativo["ticker"],
                    "nome": ativo["nome"],
                    "tipo": ativo["tipo"],
                    "moeda": ativo["moeda"],
                    "quantidade": round(qtd_atual, 6),
                    "preco_medio": preco_medio,
                    "custo_posicao": custo_posicao,
                    "cotacao_atual": cotacao_atual,
                    "data_cotacao": data_cotacao,
                    "valor_mercado": valor_mercado,
                    "lucro_posicao": lucro_posicao,
                    "rentabilidade_pct": rentab_pct,
                    "proventos_recebidos": round(proventos["total"], 2),
                    "custos_taxas": round(custos["total"], 2),
                    "lucro_realizado_vendas": round(receita_vendas - (preco_medio * vendas["qtd"]), 2) if vendas["qtd"] > 0 else 0,
                })

        # Totais
        total_investido = sum(p["custo_posicao"] for p in posicoes)
        total_mercado = sum(p["valor_mercado"] for p in posicoes if p["valor_mercado"] is not None)
        total_proventos = sum(p["proventos_recebidos"] for p in posicoes)

        return {
            "posicoes": posicoes,
            "resumo": {
                "total_investido": round(total_investido, 2),
                "total_valor_mercado": round(total_mercado, 2) if total_mercado else None,
                "lucro_nao_realizado": round(total_mercado - total_investido, 2) if total_mercado else None,
                "total_proventos": round(total_proventos, 2),
                "quantidade_ativos": len(posicoes),
            },
        }


def rentabilidade_carteira(
    user_id: str,
    data_inicio: Optional[str] = None,
    data_fim: Optional[str] = None,
) -> dict:
    """Calcula rentabilidade da carteira num período comparando com benchmarks.

    Os dados de benchmark (CDI, IBOV) devem ser buscados externamente
    pela LLM usando web_search e passados via cotações ou contexto.
    Este método retorna os dados do usuário para a LLM comparar.
    """
    with db() as conn:
        # Total investido (compras) no período
        compras_q = """
            SELECT COALESCE(SUM(valor_total), 0) AS total
            FROM transacoes_investimento
            WHERE user_id = ? AND tipo = 'compra'
        """
        vendas_q = """
            SELECT COALESCE(SUM(valor_total), 0) AS total
            FROM transacoes_investimento
            WHERE user_id = ? AND tipo = 'venda'
        """
        proventos_q = """
            SELECT COALESCE(SUM(valor_total), 0) AS total
            FROM transacoes_investimento
            WHERE user_id = ? AND tipo IN ('dividendo', 'jcp', 'rendimento')
        """
        params: list = [user_id]
        date_filter = ""
        if data_inicio:
            date_filter += " AND data >= ?"
            params.append(data_inicio)
        if data_fim:
            date_filter += " AND data <= ?"
            params.append(data_fim)

        compras = conn.execute(compras_q + date_filter, tuple(params)).fetchone()
        vendas = conn.execute(vendas_q + date_filter, tuple(params)).fetchone()
        proventos = conn.execute(proventos_q + date_filter, tuple(params)).fetchone()

        # Composição por tipo de ativo
        composicao = conn.execute(
            """SELECT a.tipo, COUNT(DISTINCT a.id) as qtd_ativos,
                      COALESCE(SUM(t.valor_total), 0) as total_investido
               FROM ativos a
               JOIN transacoes_investimento t ON t.ativo_id = a.id AND t.tipo = 'compra'
               WHERE a.user_id = ? AND a.ativo = 1
               GROUP BY a.tipo ORDER BY total_investido DESC""",
            (user_id,),
        ).fetchall()

        return {
            "periodo": {"inicio": data_inicio, "fim": data_fim},
            "total_compras": round(compras["total"], 2),
            "total_vendas": round(vendas["total"], 2),
            "total_proventos": round(proventos["total"], 2),
            "resultado_liquido": round(
                vendas["total"] + proventos["total"] - compras["total"], 2
            ),
            "composicao_por_tipo": [dict(c) for c in composicao],
            "nota": (
                "Para comparar com CDI e IBOV, use web_search para buscar "
                "a rentabilidade acumulada dos índices no mesmo período."
            ),
        }


def proventos_recebidos(
    user_id: str,
    ticker: Optional[str] = None,
    data_inicio: Optional[str] = None,
    data_fim: Optional[str] = None,
) -> dict:
    """Lista proventos recebidos (dividendos, JCP, rendimentos)."""
    with db() as conn:
        query = """
            SELECT a.ticker, t.tipo, t.valor_total, t.data, t.observacao
            FROM transacoes_investimento t
            JOIN ativos a ON t.ativo_id = a.id
            WHERE t.user_id = ?
              AND t.tipo IN ('dividendo', 'jcp', 'rendimento', 'amortizacao')
        """
        params: list = [user_id]

        if ticker:
            query += " AND UPPER(a.ticker) = ?"
            params.append(ticker.strip().upper())
        if data_inicio:
            query += " AND t.data >= ?"
            params.append(data_inicio)
        if data_fim:
            query += " AND t.data <= ?"
            params.append(data_fim)

        query += " ORDER BY t.data DESC"
        rows = conn.execute(query, tuple(params)).fetchall()

        total = sum(r["valor_total"] for r in rows)

        # Agrupamento por ticker
        por_ticker: dict[str, float] = {}
        for r in rows:
            por_ticker[r["ticker"]] = por_ticker.get(r["ticker"], 0) + r["valor_total"]

        return {
            "proventos": [dict(r) for r in rows],
            "total": round(total, 2),
            "por_ticker": {k: round(v, 2) for k, v in sorted(por_ticker.items(), key=lambda x: x[1], reverse=True)},
        }
