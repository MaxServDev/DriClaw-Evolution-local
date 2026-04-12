"""
src/providers/provider_factory.py — DriClaw
Factory Pattern: instancia o provedor de LLM ativo conforme LLM_PROVIDER no config.
"""
import logging

import config

from .base_provider import ILlmProvider
from .deepseek_provider import DeepSeekProvider
from .gemini_provider import GeminiProvider
from .openai_provider import OpenAIProvider

logger = logging.getLogger(__name__)

# Providers suportados: nome → classe
_PROVIDER_MAP = {
    "gemini": GeminiProvider,
    "deepseek": DeepSeekProvider,
    "openai": OpenAIProvider,
}


class ProviderFactory:
    """Cria e retorna o provedor LLM configurado no .env (LLM_PROVIDER)."""

    @staticmethod
    def create() -> ILlmProvider:
        """Instancia o provedor ativo.

        Returns:
            Instância de ILlmProvider pronta para uso.

        Raises:
            ValueError: Se LLM_PROVIDER não for um provedor suportado.
            EnvironmentError: Se a API key do provedor escolhido estiver ausente.
        """
        provider_name = config.LLM_PROVIDER.lower()

        if provider_name not in _PROVIDER_MAP:
            supported = ", ".join(_PROVIDER_MAP.keys())
            raise ValueError(
                f"[ProviderFactory] Provedor '{provider_name}' não suportado. "
                f"Suportados: {supported}"
            )

        # Validar API key específica do provedor
        if provider_name == "gemini":
            if not config.GEMINI_API_KEY:
                raise EnvironmentError("[ProviderFactory] GEMINI_API_KEY não configurada.")
            instance = GeminiProvider(api_key=config.GEMINI_API_KEY)

        elif provider_name == "deepseek":
            if not config.DEEPSEEK_API_KEY:
                raise EnvironmentError("[ProviderFactory] DEEPSEEK_API_KEY não configurada.")
            instance = DeepSeekProvider(api_key=config.DEEPSEEK_API_KEY)

        elif provider_name == "openai":
            if not config.OPENAI_API_KEY:
                raise EnvironmentError("[ProviderFactory] OPENAI_API_KEY não configurada.")
            instance = OpenAIProvider(api_key=config.OPENAI_API_KEY)

        else:
            # Fallback genérico (nunca deve chegar aqui dado o check acima)
            raise ValueError(f"[ProviderFactory] Provedor não implementado: {provider_name}")

        logger.info(f"[ProviderFactory] Provedor ativo: {provider_name}")
        return instance
