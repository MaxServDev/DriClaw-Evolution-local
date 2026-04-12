"""
src/tools/web_search.py — DriClaw
Ferramenta de busca web via Tavily API.
"""
import datetime
import logging
from typing import Any

import httpx

import config

from .base_tool import BaseTool

logger = logging.getLogger(__name__)

class WebSearchTool(BaseTool):
    """Ferramenta que permite ao agente pesquisar informações na internet em tempo real via Tavily."""

    name = "web_search"
    description = (
        "BUSCA WEB GERAL. Use para pesquisar fatos, conhecimentos gerais, turismo, cultura ou pesquisas técnicas. "
        "Argumentos:\n"
        "- query: O termo de pesquisa.\n"
        "- topic: 'general' (padrão), 'news' (eventos atuais em tempo real) ou 'finance'.\n"
        "- max_results: Quantidade de resultados (máximo 20).\n"
        "- start_date / end_date: Datas no formato YYYY-MM-DD para buscas temporais.\n"
        "- country: 'brazil' (padrão) ou outro país em inglês (ex: 'france', 'germany', 'spain')."
    )

    async def execute(
        self,
        conversation_id: str,
        user_id: str = "default_user",
        **kwargs: Any
    ) -> str:
        """Executa a pesquisa na Tavily com parâmetros avançados."""
        query = kwargs.get("query", "")
        topic = kwargs.get("topic", "general")
        max_results = int(kwargs.get("max_results", 5))
        start_date = kwargs.get("start_date")
        end_date = kwargs.get("end_date")
        country = kwargs.get("country", "brazil")
        if not config.TAVILY_API_KEY:
            logger.warning("[WebSearch] TAVILY_API_KEY não configurada.")
            return "⚠️ Erro: TAVILY_API_KEY não configurada no servidor. Avise o administrador."

        if not query:
            return "Por favor, forneça um termo de pesquisa."

        # Datas padrão: hoje se não especificado
        today = datetime.date.today().isoformat()
        s_date = start_date if start_date else today
        e_date = end_date if end_date else today

        url = "https://api.tavily.com/search"
        headers = {
            "Authorization": f"Bearer {config.TAVILY_API_KEY}",
            "Content-Type": "application/json"
        }

        # Payload seguindo as novas instruções do usuário
        payload = {
            "query": query,
            "topic": topic,
            "search_depth": "advanced", # Forçado como advanced conforme pedido
            "chunks_per_source": 3,     # Conforme pedido
            "max_results": min(max(max_results, 1), 20),
            "time_range": None,
            "auto_parameters": False,
            "country": country,
            "include_answer": False,
            "include_raw_content": False,
            "include_images": False,
            "include_image_descriptions": False,
            "include_favicon": False,
            "include_usage": False
        }

        # Adiciona datas apenas se fornecidas e se forem válidas (distintas)
        if start_date:
            payload["start_date"] = start_date
        if end_date and end_date != start_date:
            payload["end_date"] = end_date
        elif end_date == start_date and end_date is not None:
             logger.warning(f"[WebSearch] start_date e end_date idênticos ({start_date}). Omitindo end_date para evitar erro 400.")

        try:
            logger.info(f"[WebSearch] Pesquisando (Advanced/Tavily): '{query}' | Topic: {topic} | Datas: {s_date} a {e_date}")
            async with httpx.AsyncClient() as client:
                response = await client.post(url, headers=headers, json=payload, timeout=25.0)
                response.raise_for_status()
                data = response.json()
                results = data.get("results", [])

                return {
                    "source": "Tavily",
                    "topic": topic,
                    "country": country,
                    "results": [
                        {
                            "title": res.get("title"),
                            "url": res.get("url"),
                            "content": res.get("content")
                        }
                        for res in results
                    ]
                }

        except httpx.HTTPStatusError as e:
            error_details = e.response.text
            logger.error(f"[WebSearch] Erro HTTP {e.response.status_code}: {error_details}")
            return f"⚠️ Erro técnico na busca (HTTP {e.response.status_code}). Detalhe: {error_details}"
        except Exception as e:
            logger.error(f"[WebSearch] Erro ao pesquisar: {e}")
            return f"⚠️ Ocorreu um erro ao acessar a internet: {str(e)}"

        return "⚠️ Erro inesperado na busca web."
