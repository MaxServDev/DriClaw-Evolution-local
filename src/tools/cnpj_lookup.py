"""
src/tools/cnpj_lookup.py — DriClaw
Ferramenta para consulta de dados de empresas brasileiras via BrasilAPI (CNPJ).
"""
import logging
import re
from typing import Any

import httpx

from src.tools.base_tool import BaseTool

logger = logging.getLogger(__name__)

class CnpjLookupTool(BaseTool):
    name = "cnpj_lookup"
    description = (
        "Consulta informações detalhadas de uma empresa brasileira usando o CNPJ. "
        "Retorna Razão Social, Nome Fantasia, Situação Cadastral, Sócios (QSA), Capital Social, etc. "
        "Parâmetros:\n"
        "- cnpj (string): O número do CNPJ (apenas dígitos ou formatado).\n"
    )

    def __init__(self) -> None:
        super().__init__()
        self.base_url = "https://brasilapi.com.br/api/cnpj/v1"

    async def execute(self, conversation_id: str, user_id: str = "default_user", **kwargs: Any) -> Any:
        cnpj_raw = kwargs.get("cnpj")
        if not cnpj_raw:
            return {"error": "O parâmetro 'cnpj' é obrigatório."}

        # Sanitização: manter apenas dígitos
        cnpj = re.sub(r"\D", "", str(cnpj_raw))

        if len(cnpj) != 14:
            return {"error": f"CNPJ inválido: '{cnpj_raw}'. Deve conter 14 dígitos."}

        logger.info(f"[CnpjLookupTool] Consultando CNPJ: {cnpj} para o usuário: {user_id}")

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                response = await client.get(f"{self.base_url}/{cnpj}")

                if response.status_code == 404:
                    return {"error": f"CNPJ {cnpj} não encontrado na base da BrasilAPI."}

                if response.status_code != 200:
                    return {"error": f"Erro na API (Status {response.status_code}): {response.text}"}

                data = response.json()
                return data

        except httpx.RequestError as exc:
            logger.error(f"[CnpjLookupTool] Erro de rede ao consultar {cnpj}: {exc}")
            return {"error": f"Falha de conexão com a BrasilAPI: {str(exc)}"}
        except Exception as e:
            logger.error(f"[CnpjLookupTool] Erro inesperado: {e}", exc_info=True)
            return {"error": f"Erro inesperado ao processar consulta: {str(e)}"}
