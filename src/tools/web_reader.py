"""
src/tools/web_reader.py — Dri
Ferramenta para extrair o conteúdo textual de uma URL específica via Tavily Extract.
"""
import logging
from typing import Any

import httpx

import config

from .base_tool import BaseTool

logger = logging.getLogger(__name__)

class WebReaderTool(BaseTool):
    """Ferramenta que permite à Dri ler o conteúdo completo de um link para resumir ou traduzir."""

    name = "web_reader"
    description = (
        "Lê o conteúdo textual de uma URL específica. Use isso SEMPRE que precisar acessar o conteúdo "
        "de um link para resumir, traduzir ou analisar, seja um link enviado pelo usuário ou encontrado em pesquisas anteriores."
    )

    async def execute(self, conversation_id: str, user_id: str = "default_user", **kwargs: Any) -> str:
        """Extrai o texto da URL usando o endpoint /extract do Tavily."""
        url = kwargs.get("url")
        if not config.TAVILY_API_KEY:
            return "⚠️ Erro: TAVILY_API_KEY não configurada. Não consigo ler links externos."

        if not url:
            return "Por favor, forneça uma URL válida para leitura."

        # Se não tiver protocolo, assume https
        if not url.startswith(("http://", "https://")):
            url = "https://" + url

        tavily_url = "https://api.tavily.com/extract"
        payload = {
            "api_key": config.TAVILY_API_KEY,
            "urls": [url]
        }

        try:
            logger.info(f"[WebReader] Lendo conteúdo de: {url}")
            async with httpx.AsyncClient() as client:
                response = await client.post(tavily_url, json=payload, timeout=30.0)
                response.raise_for_status()
                data = response.json()

                results = data.get("results", [])
                if not results:
                    return f"Não consegui extrair o texto legível desta página: {url}. Ela pode ser protegida ou carregar apenas via JavaScript pesado."

                if not results[0].get("raw_content"):
                    # Fallback: tentar pegar o 'content' se raw_content for nulo
                    content = results[0].get("raw_content") or results[0].get("content")
                    if not content:
                        return f"Não consegui extrair o texto legível desta página: {url}. Ela pode ser protegida ou carregar apenas via JavaScript pesado."
                    return content

                # Retorna o texto extraído (Tavily já limpa HTML, menus, etc)
                raw_text = results[0].get("raw_content", "")

                # Se for muito grande, a gente trunca para não estourar o context da Dri
                MAX_CHARS = 20000
                if len(raw_text) > MAX_CHARS:
                    raw_text = raw_text[:MAX_CHARS] + "\n\n[CONTEÚDO TRUNCADO PARA ECONOMIA DE CRÉDITOS]"

                return f"Conteúdo extraído de {url}:\n\n{raw_text}"

        except Exception as e:
            logger.error(f"[WebReader] Erro ao ler URL {url}: {e}")
            return f"⚠️ Ocorreu um erro ao tentar acessar esse site: {str(e)}"
