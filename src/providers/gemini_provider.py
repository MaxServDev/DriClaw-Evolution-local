"""
src/providers/gemini_provider.py — DriClaw
Provedor Google Gemini.
"""
import logging
import os
import sys
import importlib

genai = None
types = None
_GENAI_IMPORT_ERROR = None

try:
    from google import genai as _genai
    from google.genai import types as _types

    genai = _genai
    types = _types
except Exception as exc:
    try:
        # Fallback para ambientes onde o namespace `google` não exporta `genai`
        # diretamente, mas o submódulo existe.
        genai = importlib.import_module("google.genai")
        types = importlib.import_module("google.genai.types")
    except Exception as fallback_exc:
        _GENAI_IMPORT_ERROR = fallback_exc or exc

from google.api_core import exceptions as google_exceptions

from .base_provider import ILlmProvider

logger = logging.getLogger(__name__)

GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")


class GeminiProvider(ILlmProvider):
    """Integração com Google Gemini usando google-genai."""

    def __init__(self, api_key: str) -> None:
        if genai is None or types is None:
            raise ImportError(
                "[Gemini] SDK 'google-genai' indisponível no Python atual. "
                f"Executável em uso: {sys.executable}. "
                "Use a venv do projeto e instale dependências nela. "
                "Exemplo: .venv\\Scripts\\python.exe -m pip install google-genai"
            ) from _GENAI_IMPORT_ERROR

        # Configuração da API via Client
        self.client = genai.Client(api_key=api_key)
        self._model_name = GEMINI_MODEL
        logger.info(f"[Gemini] Provider iniciado | modelo: {self._model_name}")

    async def complete(self, messages: list[dict], system_prompt: str = "") -> str:
        """Envia mensagens ao Gemini e retorna o texto gerado."""
        if not messages:
            return ""

        contents = []
        for msg in messages:
            # Roles válidos no Gemini: "user" e "model"
            role = "user" if msg["role"] in ("user", "tool") else "model"

            # Parte de Texto
            if msg.get("content"):
                contents.append(
                    types.Content(
                        role=role,
                        parts=[types.Part.from_text(text=msg["content"])]
                    )
                )
            else:
                contents.append(types.Content(role=role, parts=[]))

        safety_settings = [
            types.SafetySetting(
                category=types.HarmCategory.HARM_CATEGORY_HATE_SPEECH,
                threshold=types.HarmBlockThreshold.BLOCK_NONE,
            ),
            types.SafetySetting(
                category=types.HarmCategory.HARM_CATEGORY_HARASSMENT,
                threshold=types.HarmBlockThreshold.BLOCK_NONE,
            ),
            types.SafetySetting(
                category=types.HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT,
                threshold=types.HarmBlockThreshold.BLOCK_NONE,
            ),
            types.SafetySetting(
                category=types.HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT,
                threshold=types.HarmBlockThreshold.BLOCK_NONE,
            ),
        ]

        config = types.GenerateContentConfig(
            system_instruction=system_prompt if system_prompt else None,
            safety_settings=safety_settings,
        )

        try:
            # Gera a resposta assincronamente
            response = await self.client.aio.models.generate_content(
                model=self._model_name,
                contents=contents,
                config=config,
            )

            result: str = response.text or ""
            logger.debug(f"[Gemini] Resposta recebida ({len(result)} chars)")
            return result
        except google_exceptions.ResourceExhausted:
            # Cota atingida — deixar subir para o AgentController
            # tratar (limpar memória + avisar o usuário).
            logger.warning(
                "[Gemini] ResourceExhausted — "
                "re-raising para tratamento no Controller."
            )
            raise
        except google_exceptions.GoogleAPIError as e:
            # Outros erros da API Google (permissão, modelo
            # inválido, etc.) — também devem subir.
            logger.error(f"[Gemini] Erro de API Google: {e}")
            raise
        except Exception as e:
            logger.error(f"[Gemini] Erro inesperado: {e}")
            return ""
