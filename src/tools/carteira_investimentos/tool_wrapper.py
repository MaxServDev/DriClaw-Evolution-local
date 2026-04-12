"""
src/tools/carteira_investimentos/tool_wrapper.py — DriClaw
Wrapper para expor as funções de carteira de investimentos ao AgentLoop / ToolRegistry.
"""
import inspect
import logging
from typing import Any

from src.tools.base_tool import BaseTool
from src.tools.carteira_investimentos.ativos import (
    cadastrar_ativo,
    editar_ativo,
    limpar_carteira,
    listar_ativos,
    remover_ativo,
)
from src.tools.carteira_investimentos.transacoes import (
    excluir_transacao,
    listar_transacoes,
    registrar_transacao,
    registrar_transacoes_lote,
)
from src.tools.carteira_investimentos.analise import (
    posicao_carteira,
    proventos_recebidos,
    rentabilidade_carteira,
)

logger = logging.getLogger(__name__)


def _safe_call(func, kwargs):
    """Filtra kwargs para passar apenas os parâmetros aceitos pela função."""
    sig = inspect.signature(func)
    valid_args = {k: v for k, v in kwargs.items() if k in sig.parameters}
    extras = set(kwargs.keys()) - set(valid_args.keys())
    if extras:
        logger.warning(f"[_safe_call] Parâmetros ignorados para {func.__name__}: {extras}")
    return func(**valid_args)


class CarteiraInvestimentosTool(BaseTool):
    """Tool para gestão de carteira de investimentos com banco SQLite."""

    name = "carteira_investimentos"
    description = (
        "Gerencia carteira de investimentos (ações, FIIs, renda fixa, cripto, ETFs). "
        "Ações (parâmetro 'action'):\n"
        "- 'cadastrar_ativo': reqs (ticker, tipo), opcionais (nome, moeda)\n"
        "- 'listar_ativos': opcionais (tipo)\n"
        "- 'editar_ativo': req (ticker), opcionais (nome, tipo)\n"
        "- 'remover_ativo': req (ticker)\n"
        "- 'registrar_transacao': reqs (ticker, tipo [compra/venda/dividendo/jcp/rendimento/amortizacao/taxa/imposto], "
        "quantidade, preco_unitario, data YYYY-MM-DD), opcionais (corretora, observacao, tipo_ativo)\n"
        "- 'registrar_transacoes_lote': req (transacoes: list[dict])\n"
        "- 'listar_transacoes': opcionais (ticker, tipo, data_inicio, data_fim)\n"
        "- 'excluir_transacao': req (id)\n"
        "- 'posicao_carteira': s/ reqs — retorna posição consolidada de todos os ativos\n"
        "- 'rentabilidade_carteira': opcionais (data_inicio, data_fim) — dados para análise de rentabilidade\n"
        "- 'proventos_recebidos': opcionais (ticker, data_inicio, data_fim)\n"
        "- 'salvar_cotacao': reqs (ticker, preco, data) — salva cotação atual de um ativo\n"
        "- 'limpar_carteira': s/ reqs — remove TODOS os ativos e transações\n"
    )

    def __init__(self):
        super().__init__()
        from database.investments_db import init_db
        try:
            init_db()
        except Exception as e:
            logger.error(f"[CarteiraInvestimentosTool] Falha ao inicializar banco: {e}")

    async def execute(self, conversation_id: str, user_id: str = "default_user", **kwargs: Any) -> Any:
        action = kwargs.pop("action", None)
        if not action:
            return {"error": "O parâmetro 'action' é obrigatório."}

        kwargs["user_id"] = user_id

        try:
            if action == "cadastrar_ativo":
                return _safe_call(cadastrar_ativo, kwargs)
            elif action == "listar_ativos":
                return _safe_call(listar_ativos, kwargs)
            elif action == "editar_ativo":
                return _safe_call(editar_ativo, kwargs)
            elif action == "remover_ativo":
                return _safe_call(remover_ativo, kwargs)
            elif action == "registrar_transacao":
                return _safe_call(registrar_transacao, kwargs)
            elif action == "registrar_transacoes_lote":
                return _safe_call(registrar_transacoes_lote, kwargs)
            elif action == "listar_transacoes":
                return _safe_call(listar_transacoes, kwargs)
            elif action == "excluir_transacao":
                return _safe_call(excluir_transacao, kwargs)
            elif action == "posicao_carteira":
                return _safe_call(posicao_carteira, kwargs)
            elif action == "rentabilidade_carteira":
                return _safe_call(rentabilidade_carteira, kwargs)
            elif action == "proventos_recebidos":
                return _safe_call(proventos_recebidos, kwargs)
            elif action == "salvar_cotacao":
                return self._salvar_cotacao(kwargs)
            elif action == "limpar_carteira":
                return _safe_call(limpar_carteira, kwargs)
            else:
                return {"error": f"Ação '{action}' desconhecida."}
        except Exception as e:
            logger.error(f"[CarteiraInvestimentosTool] Erro na execução ({action}): {e}", exc_info=True)
            return {"error": str(e)}

    @staticmethod
    def _salvar_cotacao(kwargs: dict) -> dict:
        """Salva/atualiza cotação de um ativo no cache."""
        from database.investments_db import db
        ticker = kwargs.get("ticker", "").strip().upper()
        preco = float(kwargs.get("preco", 0))
        data = kwargs.get("data", "")
        fonte = kwargs.get("fonte", "web_search")

        if not ticker or not preco or not data:
            return {"error": "Parâmetros ticker, preco e data são obrigatórios."}

        with db() as conn:
            conn.execute(
                """INSERT INTO cotacoes (ticker, preco, data, fonte)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(ticker, data) DO UPDATE SET preco = excluded.preco, fonte = excluded.fonte""",
                (ticker, preco, data, fonte),
            )
            return {"status": "sucesso", "ticker": ticker, "preco": preco, "data": data}
