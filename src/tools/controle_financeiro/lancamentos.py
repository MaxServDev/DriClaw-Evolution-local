import datetime
import unicodedata
from typing import Optional

from database.finance_db import db


def _normalize_text(value: str) -> str:
    """Normaliza para comparação textual tolerante."""
    normalized = unicodedata.normalize("NFKD", value or "")
    no_accents = "".join(
        ch for ch in normalized if not unicodedata.combining(ch)
    )
    return no_accents.lower().strip()


def _add_months(d_str: str, months: int) -> str:
    d = datetime.datetime.strptime(d_str, "%Y-%m-%d").date()
    month = d.month - 1 + months
    year = d.year + month // 12
    month = month % 12 + 1
    day = d.day
    while True:
        try:
            new_date = d.replace(year=year, month=month, day=day)
            return new_date.strftime("%Y-%m-%d")
        except ValueError:
            day -= 1


def _get_or_create_categoria_id(
    conn,
    user_id: str,
    categoria_nome: str,
    tipo: str,
) -> int | None:
    """Retorna ID da categoria para o tipo informado, criando se necessário."""
    if not categoria_nome:
        return None

    nome_limpo = categoria_nome.strip()
    row = conn.execute(
        """
        SELECT id
        FROM categorias
        WHERE user_id = ?
          AND TRIM(LOWER(nome)) = TRIM(LOWER(?))
          AND tipo = ?
        """,
        (user_id, nome_limpo, tipo),
    ).fetchone()
    if row:
        return row["id"]

    # Fallback para bancos legados com UNIQUE(user_id, nome):
    # se já existir categoria com mesmo nome em outro tipo,
    # reutilizamos o ID para evitar erro de constraint.
    legacy_row = conn.execute(
        """
        SELECT id
        FROM categorias
        WHERE user_id = ?
          AND TRIM(LOWER(nome)) = TRIM(LOWER(?))
        """,
        (user_id, nome_limpo),
    ).fetchone()
    if legacy_row:
        return legacy_row["id"]

    conn.execute(
        """
        INSERT OR IGNORE INTO categorias (user_id, nome, tipo)
        VALUES (?, ?, ?)
        """,
        (user_id, nome_limpo, tipo),
    )
    row = conn.execute(
        """
        SELECT id
        FROM categorias
        WHERE user_id = ?
          AND TRIM(LOWER(nome)) = TRIM(LOWER(?))
          AND tipo = ?
        """,
        (user_id, nome_limpo, tipo),
    ).fetchone()
    if row:
        return row["id"]

    legacy_row = conn.execute(
        """
        SELECT id
        FROM categorias
        WHERE user_id = ?
          AND TRIM(LOWER(nome)) = TRIM(LOWER(?))
        """,
        (user_id, nome_limpo),
    ).fetchone()
    return legacy_row["id"] if legacy_row else None

def registrar_lancamento(user_id: str, descricao: str, valor: float, tipo: str, data: str, status: Optional[str] = 'pago', categoria_nome: Optional[str] = 'Outros', conta_nome: Optional[str] = 'Conta Corrente Principal', recorrencia_meses: int = 1, data_pagamento: Optional[str] = None) -> dict:
    """Registra uma nova receita ou despesa no banco de dados."""
    # Se status é 'pago' e não informou data_pagamento, usa a data de hoje
    if status == 'pago' and not data_pagamento:
        data_pagamento = datetime.date.today().strftime("%Y-%m-%d")

    with db() as conn:
        categoria_id = _get_or_create_categoria_id(
            conn,
            user_id,
            categoria_nome or "Outros",
            tipo,
        )

        conta_row = conn.execute("SELECT id FROM contas WHERE user_id = ? AND nome LIKE ?", (user_id, f"%{conta_nome}%",)).fetchone()
        conta_id = conta_row['id'] if conta_row else 1  # Ideal is select primary default

        ids = []
        for i in range(max(1, recorrencia_meses)):
            current_date = _add_months(data, i)
            desc_atual = f"{descricao} ({i+1}/{recorrencia_meses})" if recorrencia_meses > 1 else descricao
            # Só a primeira parcela recebe data_pagamento (se pago); as demais ficam pendentes
            dp = data_pagamento if i == 0 and status == 'pago' else None
            st = status if i == 0 else 'pendente'
            cursor = conn.execute('''
                INSERT INTO lancamentos (user_id, descricao, valor, tipo, data, status, categoria_id, conta_id, data_pagamento)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (user_id, desc_atual, abs(valor), tipo, current_date, st, categoria_id, conta_id, dp))
            ids.append(cursor.lastrowid)

        return {
            "status": "sucesso",
            "ids_gerados": ids,
            "descricao_base": descricao,
            "meses_gerados": recorrencia_meses,
            "valor": abs(valor),
            "tipo": tipo
        }

def registrar_lancamentos_lote(user_id: str, lancamentos: list[dict]) -> dict:
    """Registra uma lista de lançamentos."""
    resultados = []
    # Se todos os lançamentos têm a mesma categoria_nome e tipo, busca/cria uma vez só
    if lancamentos:
        first = lancamentos[0]
        cat_nome = first.get('categoria_nome', 'Outros')
        tipo = first.get('tipo', 'despesa')
        all_same_cat = all((item.get('categoria_nome', 'Outros').strip().lower() == cat_nome.strip().lower() and item.get('tipo', 'despesa') == tipo) for item in lancamentos)
    else:
        all_same_cat = False
    categoria_id = None
    if all_same_cat:
        with db() as conn:
            categoria_id = _get_or_create_categoria_id(
                conn,
                user_id,
                cat_nome,
                tipo,
            )
    for item in lancamentos:
        try:
            res = registrar_lancamento(
                user_id=user_id,
                descricao=item.get('descricao', ''),
                valor=float(item.get('valor', 0.0)),
                tipo=item.get('tipo', 'despesa'),
                data=item.get('data', ''),
                status=item.get('status', 'pago'),
                categoria_nome=item.get('categoria_nome', 'Outros'),
                conta_nome=item.get('conta_nome', 'Conta Corrente Principal'),
                recorrencia_meses=int(item.get('recorrencia_meses', 1))
            )
            resultados.append({"descricao": item.get('descricao'), "status": "sucesso", "ids_gerados": res.get("ids_gerados")})
        except Exception as e:
            resultados.append({"descricao": item.get('descricao'), "status": "erro", "erro": str(e)})
    return {"status": "lote_concluido", "resultados": resultados}

def listar_lancamentos(user_id: str, data_inicio: Optional[str] = None, data_fim: Optional[str] = None, status: Optional[str] = None, categoria_nome: Optional[str] = None, descricao: Optional[str] = None, tipo: Optional[str] = None) -> dict:
    """Retorna lançamentos podendo filtrar..."""
    with db() as conn:
        base_query = '''
            SELECT l.id, l.descricao, l.valor, l.tipo, l.data, l.status, l.data_pagamento, c.nome as categoria, co.nome as conta
            FROM lancamentos l
            LEFT JOIN categorias c ON l.categoria_id = c.id
            LEFT JOIN contas co ON l.conta_id = co.id
            WHERE l.user_id = ?
        '''

        params = [user_id]
        if data_inicio and data_fim:
            if len(data_inicio) == 7 and len(data_fim) == 7:
                base_query += " AND strftime('%Y-%m', l.data) >= ? AND strftime('%Y-%m', l.data) <= ?"
            else:
                base_query += " AND l.data >= ? AND l.data <= ?"
            params.extend([data_inicio, data_fim])
        elif data_inicio:
            if len(data_inicio) == 7:
                base_query += " AND strftime('%Y-%m', l.data) = ?"
            else:
                base_query += " AND l.data = ?"
            params.append(data_inicio)

        if status:
            base_query += " AND LOWER(l.status) = ?"
            params.append(status.lower())

        if tipo:
            base_query += " AND LOWER(l.tipo) = ?"
            params.append(tipo.lower())

        if categoria_nome:
            base_query += " AND LOWER(c.nome) LIKE ?"
            params.append(f"%{categoria_nome.lower()}%")

        if descricao:
            base_query += " AND LOWER(l.descricao) LIKE ?"
            params.append(f"%{descricao.lower()}%")

        base_query += " ORDER BY l.data ASC"

        cursor = conn.execute(base_query, tuple(params))
        rows = cursor.fetchall()

        return {
            "data_inicio": data_inicio,
            "data_fim": data_fim,
            "resultados": [dict(r) for r in rows]
        }


def mark_paid_lote(
    user_id: str,
    ids: Optional[list[int]] = None,
    data_pagamento: Optional[str] = None,
    data_inicio: Optional[str] = None,
    data_fim: Optional[str] = None,
    tipo: Optional[str] = None,
    status: Optional[str] = "pendente",
    categoria_nome: Optional[str] = None,
    descricao: Optional[str] = None,
    max_itens: int = 200,
) -> dict:
    """Marca vários lançamentos como pagos.

    Fluxo:
    - Se `ids` vier preenchido, usa os IDs informados.
    - Se `ids` não vier, busca por filtros usando `listar_lancamentos`.
    """
    target_ids: list[int] = []

    if ids:
        target_ids = [int(i) for i in ids if i is not None]
    else:
        query = listar_lancamentos(
            user_id=user_id,
            data_inicio=data_inicio,
            data_fim=data_fim,
            status=status,
            categoria_nome=categoria_nome,
            descricao=descricao,
            tipo=tipo,
        )
        rows = query.get("resultados", [])[: max(1, int(max_itens))]
        target_ids = [int(r["id"]) for r in rows if r.get("id") is not None]

    if not target_ids:
        return {
            "status": "vazio",
            "mensagem": "Nenhum lançamento encontrado para marcar como pago.",
            "ids_marcados": [],
            "total_marcados": 0,
        }

    resultados = []
    for num_id in target_ids:
        res = editar_lancamento(
            user_id=user_id,
            id=num_id,
            status="pago",
            data_pagamento=data_pagamento,
        )
        resultados.append({"id": num_id, "status": res.get("status")})

    sucesso = [r for r in resultados if r.get("status") == "sucesso"]
    erro = [r for r in resultados if r.get("status") != "sucesso"]
    return {
        "status": "sucesso" if sucesso else "erro",
        "ids_marcados": [r["id"] for r in sucesso],
        "total_marcados": len(sucesso),
        "total_erros": len(erro),
        "erros": erro,
    }

def editar_lancamento(user_id: str, id: int, descricao: Optional[str] = None, valor: Optional[float] = None, data: Optional[str] = None, status: Optional[str] = None, categoria_nome: Optional[str] = None, conta_nome: Optional[str] = None, data_pagamento: Optional[str] = None) -> dict:
    """Edita campos basicos de um lançamento via ID."""
    id = int(id)
    updates = []
    params = []
    if descricao is not None:
        updates.append("descricao = ?")
        params.append(descricao)
    if valor is not None:
        updates.append("valor = ?")
        params.append(abs(valor))
    if data is not None:
        updates.append("data = ?")
        params.append(data)
    if status is not None:
        updates.append("status = ?")
        params.append(status)
        # Ao marcar como pago, preenche data_pagamento automaticamente se não informada
        if status == 'pago' and data_pagamento is None:
            data_pagamento = datetime.date.today().strftime("%Y-%m-%d")
    if data_pagamento is not None:
        updates.append("data_pagamento = ?")
        params.append(data_pagamento)

    with db() as conn:
        # Check ownership first
        row = conn.execute("SELECT id FROM lancamentos WHERE id = ? AND user_id = ?", (id, user_id)).fetchone()
        if not row:
            return {"status": "erro", "motivo": "Lançamento não encontrado ou acesso negado."}

        if categoria_nome is not None:
            cat_row = conn.execute("SELECT id FROM categorias WHERE user_id = ? AND nome LIKE ?", (user_id, f"%{categoria_nome}%")).fetchone()
            if cat_row:
                updates.append("categoria_id = ?")
                params.append(cat_row['id'])
            else:
                lanc = conn.execute("SELECT tipo FROM lancamentos WHERE id = ?", (id,)).fetchone()
                if lanc:
                    cursor_cat = conn.execute("INSERT INTO categorias (user_id, nome, tipo) VALUES (?, ?, ?)", (user_id, categoria_nome, lanc['tipo']))
                    updates.append("categoria_id = ?")
                    params.append(cursor_cat.lastrowid)

        if conta_nome is not None:
            conta_row = conn.execute("SELECT id FROM contas WHERE user_id = ? AND nome LIKE ?", (user_id, f"%{conta_nome}%")).fetchone()
            if conta_row:
                updates.append("conta_id = ?")
                params.append(conta_row['id'])

        if not updates:
            return {"status": "erro", "motivo": "Nenhuma alteração enviada"}

        query = f"UPDATE lancamentos SET {', '.join(updates)} WHERE id = ? AND user_id = ?"
        params.extend([id, user_id])

        cursor = conn.execute(query, tuple(params))
        if cursor.rowcount > 0:
            return {"status": "sucesso", "id": id, "mensagem": "Lançamento editado."}
        return {"status": "erro", "motivo": "Lançamento não encontrado."}

def excluir_lancamento(user_id: str, id: int) -> dict:
    """Deleta lançamentos por ID"""
    id = int(id)
    with db() as conn:
        cursor = conn.execute("DELETE FROM lancamentos WHERE id = ? AND user_id = ?", (id, user_id))
        if cursor.rowcount > 0:
            return {"status": "sucesso", "mensagem": f"ID {id} excluído."}
        return {"status": "erro", "mensagem": f"ID {id} não encontrado ou acesso negado."}

def excluir_lancamentos_lote(user_id: str, ids: list[int]) -> dict:
    """Deleta múltiplos lançamentos."""
    resultados = []
    for num_id in ids:
        try:
            res = excluir_lancamento(user_id, num_id)
            resultados.append({"id": num_id, "status": res.get("status"), "mensagem": res.get("mensagem")})
        except Exception as e:
            resultados.append({"id": num_id, "status": "erro", "mensagem": str(e)})
    return {"status": "lote_excluido", "resultados": resultados}


def excluir_por_descricao_mes(
    user_id: str,
    descricao: str,
    mes: str,
    tipo: Optional[str] = None,
    max_itens: int = 50,
) -> dict:
    """Exclui lançamentos por descrição parcial em um mês (YYYY-MM)."""
    if not descricao or len(descricao.strip()) < 2:
        return {
            "status": "erro",
            "motivo": "descricao deve ter ao menos 2 caracteres",
        }

    mes_norm = (mes or "").strip()
    if len(mes_norm) != 7:
        return {
            "status": "erro",
            "motivo": "mes deve estar no formato YYYY-MM",
        }

    alvo = _normalize_text(descricao)
    query = listar_lancamentos(
        user_id=user_id,
        data_inicio=mes_norm,
        data_fim=mes_norm,
        tipo=tipo,
    )
    rows = query.get("resultados", [])

    matches = []
    for row in rows:
        desc_row = _normalize_text(str(row.get("descricao", "")))
        if alvo in desc_row:
            matches.append(row)

    if not matches:
        return {
            "status": "vazio",
            "mes": mes_norm,
            "descricao": descricao,
            "tipo": tipo,
            "apagados": 0,
            "ids": [],
        }

    matches = matches[: max(1, int(max_itens))]
    ids = [int(item["id"]) for item in matches if item.get("id") is not None]
    result = excluir_lancamentos_lote(user_id=user_id, ids=ids)

    sucesso = [
        r for r in result.get("resultados", []) if r.get("status") == "sucesso"
    ]
    total_valor = sum(float(item.get("valor", 0) or 0) for item in matches)

    return {
        "status": "sucesso",
        "mes": mes_norm,
        "descricao": descricao,
        "tipo": tipo,
        "apagados": len(sucesso),
        "ids": ids,
        "total_valor_apagado": round(total_valor, 2),
    }
