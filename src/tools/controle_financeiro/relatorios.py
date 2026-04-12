from typing import Any

from database.finance_db import db


def resumo_mensal(user_id: str, mes: str) -> dict:
    """Gera o resumo unificado de Receitas, Despesas e Saldo do mes atual (YYYY-MM), além das top 5 despesas."""
    with db() as conn:
        # Totais por Tipo
        totais = conn.execute('''
            SELECT tipo, SUM(valor) as total 
            FROM lancamentos 
            WHERE user_id = ? AND strftime('%Y-%m', data) = ?
            GROUP BY tipo
        ''', (user_id, mes)).fetchall()

        resumo: dict[str, Any] = {"receitas": 0.0, "despesas": 0.0}
        for t in totais:
            if t['tipo'] == 'receita': resumo['receitas'] = t['total'] or 0.0
            if t['tipo'] == 'despesa': resumo['despesas'] = t['total'] or 0.0

        resumo['saldo'] = resumo['receitas'] - resumo['despesas']

        # Breakdown das Maiores Despesas (Categorias)
        breakdown = conn.execute('''
            SELECT c.nome as categoria, SUM(l.valor) as total
            FROM lancamentos l
            JOIN categorias c ON l.categoria_id = c.id
            WHERE l.user_id = ? AND strftime('%Y-%m', l.data) = ? AND l.tipo = 'despesa'
            GROUP BY c.id
            ORDER BY total DESC
            LIMIT 5
        ''', (user_id, mes)).fetchall()

        resumo['gastos_por_categoria'] = [dict(b) for b in breakdown]

        # Orçamentos Ativos neste mês estourados
        orcamentos = conn.execute('''
            SELECT c.nome, o.valor as limite, SUM(l.valor) as realizado
            FROM orcamentos o
            JOIN categorias c ON o.categoria_id = c.id
            LEFT JOIN lancamentos l ON l.categoria_id = c.id AND l.user_id = o.user_id AND strftime('%Y-%m', l.data) = o.mes
            WHERE o.user_id = ? AND o.mes = ?
            GROUP BY c.id
        ''', (user_id, mes)).fetchall()

        resumo['status_orcamentos'] = []
        for o in orcamentos:
             r = o['realizado'] or 0.0
             st = {"categoria": o['nome'], "limite": o['limite'], "realizado": r, "estourou": r > o['limite']}
             resumo['status_orcamentos'].append(st)

        return {"mes": mes, "resumo": resumo}
