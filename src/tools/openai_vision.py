"""
src/tools/openai_vision.py — DriClaw
Ferramenta de Visão Computacional usando GPT-4o.
Atua como os "Olhos" da Dri, permitindo que o Cérebro (Gemini/DeepSeek) descreva imagens.
"""
import logging
from typing import Any

from openai import AsyncOpenAI

import config
from src.tools.base_tool import BaseTool

logger = logging.getLogger(__name__)

class VisionAssistantTool(BaseTool):
    """Analisa imagens enviadas pelo usuário usando GPT-4o Vision."""

    name = "vision_analysis"
    description = (
        "Analisa e descreve imagens que o usuário enviou nesta conversa. "
        "Use sempre que houver uma imagem no contexto ou quando o usuário pedir para 'ver' algo. "
        "Argumentos: 'prompt' (O que você quer que eu procure ou descreva na imagem)."
    )

    def __init__(self):
        self._client = None
        if config.OPENAI_API_KEY:
            self._client = AsyncOpenAI(api_key=config.OPENAI_API_KEY)

    async def execute(self, conversation_id: str, user_id: str = "default_user", **kwargs: Any) -> Any:
        """
        Executa a análise de visão. 
        Nota: Espera que 'image_b64' e 'image_mimetype' estejam nos kwargs, 
        injetados pelo AgentLoop a partir do contexto da mensagem.
        """
        if not self._client:
            return {"error": "OPENAI_API_KEY não configurada. Visão indisponível."}

        image_b64 = kwargs.get("image_b64")
        image_mimetype = kwargs.get("image_mimetype")
        prompt = kwargs.get("prompt")
        if not prompt:
             return {"error": "Um 'prompt' descritivo é obrigatório para a análise de visão."}

        if not image_b64:
            return {"error": "Nenhuma imagem encontrada no contexto atual para análise."}

        logger.info(f"[VisionTool] Analisando imagem ({image_mimetype}) para conv={conversation_id}")

        try:
            response = await self._client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:{image_mimetype};base64,{image_b64}"
                                },
                            },
                        ],
                    }
                ],
                max_tokens=1000,
            )
            analysis = response.choices[0].message.content
            logger.info(f"[VisionTool] Análise concluída: {len(analysis)} chars")
            return {"status": "success", "analysis": analysis}
        except Exception as e:
            logger.error(f"[VisionTool] Erro na API OpenAI: {e}")
            return {"status": "error", "message": str(e)}
