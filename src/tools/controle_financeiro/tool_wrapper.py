"""
src/tools/controle_financeiro/tool_wrapper.py — DriClaw
Wrapper para expor as funções de finanças ao AgentLoop / ToolRegistry
"""
import inspect
import logging
from typing import Any

from src.tools.base_tool import BaseTool
from src.tools.controle_financeiro.contas_categorias import (
    criar_categoria,
    criar_conta,
    definir_orcamento,
    listar_categorias,
    listar_contas,
)
from src.tools.controle_financeiro.lancamentos import (
    editar_lancamento,
    excluir_lancamento,
    excluir_lancamentos_lote,
    excluir_por_descricao_mes,
    listar_lancamentos,
    mark_paid_lote,
    registrar_lancamento,
    registrar_lancamentos_lote,
)
from src.tools.controle_financeiro.relatorios import resumo_mensal

logger = logging.getLogger(__name__)

def _safe_call(func, kwargs):
    """Filtra os kwargs para passar apenas os parâmetros que a função aceita."""
    sig = inspect.signature(func)
    valid_args = {k: v for k, v in kwargs.items() if k in sig.parameters}
    # Loga os parâmetros extras que foram ignorados (para debug)
    extras = set(kwargs.keys()) - set(valid_args.keys())
    if extras:
        logger.warning(f"[_safe_call] Parâmetros ignorados para {func.__name__}: {extras}")
    return func(**valid_args)

class ControleFinanceiroTool(BaseTool):
    """Tool para integração com o banco SQLite de finanças."""

    name = "controle_financeiro"
    description = (
        "Gerencia finanças (despesas, receitas, contas a pagar, orçamentos). Ações (parâmetro 'action'):\n"
        "- 'list_pending': alias para listar contas a pagar (despesas pendentes)\n"
        "- 'list_by_period': alias para listar por período\n"
        "- 'registrar_lancamento': reqs (descricao, valor, tipo, data), opcionais(status, categoria_nome, conta_nome, recorrencia_meses, data_pagamento YYYY-MM-DD)\n"
        "- 'registrar_lancamentos_lote': req (lancamentos: list[dict]), onde cada dict tem a estrutura do registrar_lancamento\n"
        "- 'listar_lancamentos': opcionais(data_inicio YYYY-MM-DD, data_fim YYYY-MM-DD, status, categoria_nome, descricao). Retorna campo 'data' (vencimento) e 'data_pagamento' (quando foi pago, null se pendente)\n"
        "- 'editar_lancamento': req (id), opcionais(descricao, valor, data, status, categoria_nome, conta_nome, data_pagamento YYYY-MM-DD)\n"
        "- 'excluir_lancamento': req (id)\n"
        "- 'excluir_lancamentos_lote': req (ids: list[int])\n"
        "- 'excluir_por_descricao_mes': req (descricao, mes YYYY-MM), opcionais(tipo, max_itens)\n"
        "- 'criar_conta': req (nome, tipo), opcional(saldo_ini)\n"
        "- 'listar_contas': s/ reqs\n"
        "- 'criar_categoria': req (nome, tipo)\n"
        "- 'listar_categorias': req (tipo)\n"
        "- 'definir_orcamento': req (categoria_nome, mes, valor)\n"
        "- 'resumo_mensal': req (mes YYYY-MM)\n"
        "- 'mark_paid': req (id), opcional(data_pagamento YYYY-MM-DD) — marca "
        "lançamento como pago (data_pagamento=hoje se não informada)\n"
        "- 'mark_paid_lote': opcional(ids: list[int]) OU filtros(data_inicio, "
        "data_fim, tipo, status, categoria_nome, descricao), opcional("
        "data_pagamento YYYY-MM-DD)\n"
    )

    def __init__(self):
        super().__init__()
        from database.finance_db import init_db
        try:
            init_db()
        except Exception as e:
            logger.error(f"[ControleFinanceiroTool] Falha ao inicializar banco: {e}")

    async def execute(self, conversation_id: str, user_id: str = "default_user", **kwargs: Any) -> Any:
        action = kwargs.pop("action", None)
        if not action:
            return {"error": "O parâmetro 'action' é obrigatório."}

        # Injete user_id explicitamente nos argumentos para ser repassado ao _safe_call
        kwargs["user_id"] = user_id

        try:
            if action == "list_pending":
                kwargs.setdefault("status", "pendente")
                kwargs.setdefault("tipo", "despesa")
                return _safe_call(listar_lancamentos, kwargs)
            elif action == "list_by_period":
                return _safe_call(listar_lancamentos, kwargs)
            if action == "registrar_lancamento":
                return _safe_call(registrar_lancamento, kwargs)
            elif action == "registrar_lancamentos_lote":
                return _safe_call(registrar_lancamentos_lote, kwargs)
            elif action == "listar_lancamentos":
                return _safe_call(listar_lancamentos, kwargs)
            elif action == "editar_lancamento":
                return _safe_call(editar_lancamento, kwargs)
            elif action == "excluir_lancamento":
                return _safe_call(excluir_lancamento, kwargs)
            elif action == "excluir_lancamentos_lote":
                return _safe_call(excluir_lancamentos_lote, kwargs)
            elif action == "excluir_por_descricao_mes":
                return _safe_call(excluir_por_descricao_mes, kwargs)
            elif action == "criar_conta":
                return _safe_call(criar_conta, kwargs)
            elif action == "listar_contas":
                return _safe_call(listar_contas, kwargs)
            elif action == "criar_categoria":
                return _safe_call(criar_categoria, kwargs)
            elif action == "listar_categorias":
                return _safe_call(listar_categorias, kwargs)
            elif action == "definir_orcamento":
                return _safe_call(definir_orcamento, kwargs)
            elif action == "resumo_mensal":
                return _safe_call(resumo_mensal, kwargs)
            elif action == "mark_paid":
                if kwargs.get("ids"):
                    return _safe_call(mark_paid_lote, kwargs)
                kwargs["status"] = "pago"
                return _safe_call(
                    editar_lancamento, kwargs
                )
            elif action == "mark_paid_lote":
                return _safe_call(mark_paid_lote, kwargs)
            else:
                return {"error": f"Ação {action} desconhecida."}
        except Exception as e:
            logger.error(f"[ControleFinanceiroTool] Erro na execução ({action}): {e}")
            return {"error": str(e)}
