"""
src/tools/news_search.py — Dri
Ferramenta especializada em notícias do Brasil via NewsData.io.
"""
import asyncio
import logging
import re
from typing import Any

import httpx

import config

from .base_tool import BaseTool

logger = logging.getLogger(__name__)

class NewsSearchTool(BaseTool):
    """Ferramenta que busca as últimas notícias do Brasil em português."""

    name = "news_search"
    description = (
        "ESPECIALIZADA EM NOTÍCIAS. Use esta ferramenta EXCLUSIVAMENTE para buscar notícias "
        "atuais, eventos de hoje no Brasil ou artigos jornalísticos. NÃO use para fatos "
        "históricos, conhecimento geral, informações técnicas ou qualquer pesquisa na internet "
        "que NÃO seja uma "
        "notícia jornalística atual (para isso, use a ferramenta de busca web geral)."
    )

    async def execute(
        self,
        conversation_id: str,
        user_id: str = "default_user",
        **kwargs: Any,
    ) -> Any:
        """Busca notícias no NewsData.io."""
        query = kwargs.get("query", "")
        if not config.NEWSDATA_API_KEY:
            logger.warning("[NewsSearch] NEWSDATA_API_KEY não configurada.")
            return "⚠️ Erro: Chave de notícias não configurada. Avise o usuário."

        # Limpeza básica de stop words (apenas se a query for longa)
        stopwords = [
            "notícias",
            "noticia",
            "hoje",
            "brasileiras",
            "brasil",
            "sobre",
            "últimas",
            "ultimas",
        ]
        clean_query = query.lower()
        if len(clean_query.split()) > 1:
            for sw in stopwords:
                # Remove apenas a palavra inteira para não quebrar termos como 'brasileirão'
                clean_query = re.sub(rf'\b{sw}\b', '', clean_query).strip()

        # Se a limpeza esvaziou a query, mantém a original mas sem a palavra 'notícias'
        if not clean_query:
            clean_query = query.lower().replace("notícias", "").replace("noticia", "").strip()

        # URL base
        url = "https://newsdata.io/api/1/latest"

        # Parâmetros base
        params = {
            "apikey": config.NEWSDATA_API_KEY,
            "country": "br",
            "language": "pt",
            "timezone": "America/Sao_Paulo",
        }

        # Lógica inteligente de busca:
        # Se restou um termo específico após a limpeza, usamos como q.
        # Se não (ex: usuário pediu apenas "notícias de hoje"), usamos categorias amplas sem q.
        if clean_query and len(clean_query) > 2:
            params["q"] = clean_query
            # Ao buscar por termo específico, não restringimos categorias para evitar 0 resultados
        else:
            # Simplificamos para evitar erro 422 'FilterLimitExceed' em planos gratuitos
            params["category"] = "top"

        try:
            logger.info(
                "[NewsSearch] Executando busca. Original: '%s' | Limpa: '%s' | Params: %s",
                query,
                clean_query,
                params,
            )
            async with httpx.AsyncClient() as client:
                retryable_status = {429, 500, 502, 503, 504}
                max_attempts = 2
                backoff_seconds = 1

                for attempt in range(1, max_attempts + 1):
                    response = await client.get(url, params=params, timeout=20.0)

                    if response.status_code in retryable_status and attempt < max_attempts:
                        logger.warning(
                            "[NewsSearch] HTTP %s no NewsData (tentativa %s/%s). Retry em %ss.",
                            response.status_code,
                            attempt,
                            max_attempts,
                            backoff_seconds,
                        )
                        await asyncio.sleep(backoff_seconds)
                        backoff_seconds *= 2
                        continue

                    response.raise_for_status()
                    data = response.json()

                    results = data.get("results", [])

                    return {
                        "ok": True,
                        "source": "NewsData",
                        "count": len(results),
                        "articles": [
                            {
                                "title": art.get("title"),
                                "link": art.get("link"),
                                "source": art.get("source_id"),
                                "description": art.get("description"),
                            }
                            for art in results[:10]
                        ],
                    }

        except httpx.HTTPStatusError as e:
            retryable = e.response.status_code in {429, 500, 502, 503, 504}
            logger.error(
                "[NewsSearch] Erro HTTP %s: %s",
                e.response.status_code,
                e.response.text,
            )
            return {
                "ok": False,
                "source": "NewsData",
                "status_code": e.response.status_code,
                "retryable": retryable,
                "error": f"NewsData {e.response.status_code}",
                "message": (
                    "Falha temporária ao buscar notícias."
                    if retryable
                    else "Falha ao buscar notícias."
                ),
                "suggested_fallback": "web_search" if retryable else None,
                "query": clean_query or query,
            }
        except Exception as e:
            logger.error(f"[NewsSearch] Erro inesperado: {e}")
            return f"⚠️ Não consegui acessar o portal de notícias agora: {str(e)}"

        return "Nenhuma notícia adicional encontrada."
