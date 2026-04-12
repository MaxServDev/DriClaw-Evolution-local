import logging
from typing import Any, Dict

from playwright.async_api import async_playwright

from src.tools.base_tool import BaseTool

logger = logging.getLogger(__name__)

class BrowserSubagentTool(BaseTool):
    name = "browser_subagent"
    description = (
        "Navegador headless para ler conteúdo de sites complexos (LinkedIn, Facebook, etc.) "
        "onde o web_reader falha. Retorna o texto extraído da página."
    )

    async def execute(self, **kwargs) -> Dict[str, Any]:
        url = kwargs.get("url")
        if not url:
            return {"error": "A URL é obrigatória."}

        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                # Simular um browser real
                context = await browser.new_context(
                    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36"
                )
                page = await context.new_page()

                logger.info(f"[BrowserTool] Navegando para {url}")
                await page.goto(url, wait_until="networkidle", timeout=60000)

                # Extrair o texto visível
                content = await page.evaluate("() => document.body.innerText")

                await browser.close()

                return {
                    "status": "success",
                    "url": url,
                    "content": content[:10000] # Limitar para não estourar o contexto
                }

        except Exception as e:
            logger.error(f"[BrowserTool] Erro ao navegar em {url}: {str(e)}")
            return {"error": f"Falha na navegação: {str(e)}"}

        return {"error": "Fluxo de execução inesperado."}
