"""
src/providers/base_provider.py — DriClaw
Interface abstrata para todos os provedores de LLM.
"""
from abc import ABC, abstractmethod


class ILlmProvider(ABC):
    """Contrato que todos os provedores de LLM devem implementar."""

    @abstractmethod
    async def complete(self, messages: list[dict], system_prompt: str = "") -> str:
        """Envia uma lista de mensagens ao LLM e retorna o texto gerado.

        Args:
            messages: Histórico de mensagens no formato [{"role": str, "content": str}].
                      Roles válidos: "user", "assistant", "tool".
            system_prompt: Instrução de sistema injetada antes das mensagens.

        Returns:
            Texto gerado pelo modelo.
        """
        ...
