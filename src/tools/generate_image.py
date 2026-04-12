"""
src/tools/generate_image.py — DriClaw
Cria imagens usando DALL-E 3 da OpenAI.
"""
import logging
import os
import uuid
from typing import Any, Dict

import httpx
from openai import AsyncOpenAI

import config
from src.tools.base_tool import BaseTool

logger = logging.getLogger(__name__)


class GenerateImageTool(BaseTool):
    """Gera imagens profissionais a partir de descrições textuais."""

    @property
    def name(self) -> str:
        return "generate_image"

    @property
    def description(self) -> str:
        return (
            "Cria uma imagem nova e original com base em uma descrição detalhada (prompt). "
            "Use quando o usuário pedir 'gere uma imagem', 'crie um desenho', etc. "
            "Sempre forneça descrições ricas e criativas para melhores resultados."
        )

    @property
    def parameters(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "prompt": {
                    "type": "string",
                    "description": "Descrição visual rica da imagem desejada (em português ou inglês).",
                },
                "size": {
                    "type": "string",
                    "enum": ["1024x1024", "1024x1792"],
                    "default": "1024x1024",
                    "description": "Tamanho da imagem. Use 1024x1792 para formato vertical (celular).",
                }
            },
            "required": ["prompt"],
        }

    async def execute(self, conversation_id: str, user_id: str = "default_user", **kwargs: Any) -> Any:
        prompt = kwargs.get("prompt")
        size = kwargs.get("size", "1024x1024")

        if not prompt:
            return {"error": "O campo 'prompt' é obrigatório para gerar uma imagem."}

        if not config.OPENAI_API_KEY:
            return {"error": "API Key da OpenAI não encontrada."}

        # Garante que o diretório temporário existe
        os.makedirs(config.TMP_DIR, exist_ok=True)

        try:
            client = AsyncOpenAI(api_key=config.OPENAI_API_KEY)

            logger.info(f"[GenerateImage] Criando imagem com prompt: {prompt[:50]}...")

            response = await client.images.generate(
                model="dall-e-3",
                prompt=prompt,
                size=size,
                quality="standard",
                n=1,
            )

            image_url = response.data[0].url
            revised_prompt = response.data[0].revised_prompt

            # Baixar a imagem para o servidor local (tmp/) para podermos enviar via WhatsApp
            async with httpx.AsyncClient() as http_client:
                img_resp = await http_client.get(image_url)
                img_resp.raise_for_status()

                filename = f"gen_img_{uuid.uuid4().hex[:8]}.png"

            local_path = os.path.abspath(os.path.join(config.TMP_DIR, filename))

            with open(local_path, "wb") as f:
                f.write(img_resp.content)

            logger.info(f"[GenerateImage] Imagem salva em: {local_path}")

            return (
                f"✅ Sucesso! Imagem gerada com o prompt revisado: '{revised_prompt}'.\n"
                f"Arquivo salvo em: {local_path}\n"
                f"[SISTEMA_SEND_IMAGE:{local_path.replace(chr(92), '/')}]"
            )

        except Exception as exc:
            logger.error(f"[GenerateImage] Falha na geração: {exc}")
            return f"Erro técnico ao gerar imagem: {str(exc)}"
