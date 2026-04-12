import logging
from typing import Any

import httpx

from .base_tool import BaseTool

logger = logging.getLogger(__name__)

class FipeLookupTool(BaseTool):
    """
    Ferramenta para consulta de preços de veículos na Tabela Fipe via BrasilAPI.
    """

    name = "fipe_lookup"
    description = (
        "Busca o preço de marcas e modelos de carros, motos e caminhões "
        "na Tabela Fipe. Requer 'fipe_code' para preços ou 'vehicle_type' "
        "(carros, motos, caminhoes) para listar marcas."
    )

    BASE_URL = "https://brasilapi.com.br/api/fipe"

    async def execute(self, conversation_id: str, user_id: str = "default_user", **kwargs: Any) -> Any:
        action = kwargs.get("action", "get_price")
        if action == "list_brands":
            return await self._list_brands(str(kwargs.get("vehicle_type", "carros")))
        elif action == "get_price":
            return await self._get_price(str(kwargs.get("fipe_code", "")))
        elif action == "list_references":
            return await self._list_references()
        else:
            return {"error": f"Ação desconhecida: {action}"}

    async def _list_brands(self, vehicle_type: str) -> Any:
        """Lista marcas por tipo (carros, motos, caminhoes)."""
        try:
            url = f"{self.BASE_URL}/marcas/v1/{vehicle_type}"
            async with httpx.AsyncClient() as client:
                response = await client.get(url, timeout=10.0)
                response.raise_for_status()
                return response.json()
        except Exception as e:
            logger.error(f"Erro ao listar marcas FIPE: {e}")
            return {"error": str(e)}

    async def _get_price(self, fipe_code: str) -> Any:
        """Busca o preço atual de um veículo pelo código FIPE."""
        if not fipe_code:
            return {"error": "Código FIPE é obrigatório."}
        try:
            url = f"{self.BASE_URL}/preco/v1/{fipe_code}"
            async with httpx.AsyncClient() as client:
                response = await client.get(url, timeout=10.0)
                response.raise_for_status()
                return response.json()
        except Exception as e:
            logger.error(f"Erro ao buscar preço FIPE ({fipe_code}): {e}")
            return {"error": str(e)}

    async def _list_references(self) -> Any:
        """Lista as tabelas de referência disponíveis (meses/anos)."""
        try:
            url = f"{self.BASE_URL}/tabelas/v1"
            async with httpx.AsyncClient() as client:
                response = await client.get(url, timeout=10.0)
                response.raise_for_status()
                return response.json()
        except Exception as e:
            logger.error(f"Erro ao listar tabelas de referência FIPE: {e}")
            return {"error": str(e)}
