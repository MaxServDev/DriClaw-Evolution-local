from database.finance_db import db


def criar_conta(user_id: str, nome: str, tipo: str = 'corrente', saldo_ini: float = 0.0) -> dict:
    """Cria uma nova conta (corrente, credito, etc)"""
    with db() as conn:
        cursor = conn.execute('''
            INSERT INTO contas (user_id, nome, tipo, saldo_ini) VALUES (?, ?, ?, ?)
        ''', (user_id, nome, tipo, saldo_ini))
        return {"status": "sucesso", "conta_id": cursor.lastrowid, "nome": nome}

def listar_contas(user_id: str) -> dict:
    """Lista todas as contas ativas do usuário."""
    with db() as conn:
        rows = conn.execute("SELECT id, nome, tipo, saldo_ini FROM contas WHERE user_id = ? AND ativo = 1", (user_id,)).fetchall()
        return {"contas": [dict(r) for r in rows]}

def criar_categoria(user_id: str, nome: str, tipo: str) -> dict:
    """Cria categoria de despesa ou receita."""
    if tipo not in ('receita', 'despesa'):
        return {"status": "erro", "motivo": "tipo deve ser receita ou despesa"}
    with db() as conn:
        conn.execute(
            '''
            INSERT OR IGNORE INTO categorias (user_id, nome, tipo)
            VALUES (?, ?, ?)
            ''',
            (user_id, nome.strip(), tipo)
        )
        return {"status": "sucesso", "nome": nome}

def listar_categorias(user_id: str, tipo: str | None = None) -> dict:
    """Lista categorias. Se tipo não vier, retorna receita e despesa."""
    tipo_norm = (tipo or "").strip().lower()
    aliases = {
        "receita": "receita",
        "receitas": "receita",
        "despesa": "despesa",
        "despesas": "despesa",
    }
    tipo_resolvido = aliases.get(tipo_norm)

    with db() as conn:
        if tipo_resolvido:
            rows = conn.execute(
                "SELECT id, nome FROM categorias WHERE user_id = ? AND tipo = ? AND ativo = 1",
                (user_id, tipo_resolvido),
            ).fetchall()
            return {f"categorias_{tipo_resolvido}": [r["nome"] for r in rows]}

        # Fallback resiliente para chamadas sem tipo/valor inválido.
        rec = conn.execute(
            "SELECT id, nome FROM categorias WHERE user_id = ? AND tipo = 'receita' AND ativo = 1",
            (user_id,),
        ).fetchall()
        des = conn.execute(
            "SELECT id, nome FROM categorias WHERE user_id = ? AND tipo = 'despesa' AND ativo = 1",
            (user_id,),
        ).fetchall()
        return {
            "categorias_receita": [r["nome"] for r in rec],
            "categorias_despesa": [r["nome"] for r in des],
        }

def definir_orcamento(user_id: str, categoria_nome: str, mes: str, valor: float) -> dict:
    """Define um teto de despesa para uma categoria em um mês específico (YYYY-MM)."""
    with db() as conn:
        # Pega a Categoria ID
        cat_row = conn.execute("SELECT id FROM categorias WHERE user_id = ? AND nome = ? AND tipo = 'despesa'", (user_id, categoria_nome)).fetchone()
        if not cat_row:
             return {"status": "erro", "motivo": f"Categoria '{categoria_nome}' não encontrada. Crie primeiro."}

        cat_id = cat_row['id']
        conn.execute('''
            INSERT INTO orcamentos (user_id, categoria_id, mes, valor) 
            VALUES (?, ?, ?, ?)
            ON CONFLICT(categoria_id, mes, user_id) DO UPDATE SET valor=excluded.valor
        ''', (user_id, cat_id, mes, abs(valor)))

        return {"status": "sucesso", "mensagem": f"Orçamento de {valor} para {categoria_nome} no mês {mes} foi salvo."}
