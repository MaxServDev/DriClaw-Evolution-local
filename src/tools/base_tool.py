"""
src/tools/base_tool.py — DriClaw
Classe base abstrata para todas as ferramentas do AgentLoop.
"""
from abc import ABC, abstractmethod
from typing import Any


class BaseTool(ABC):
    """Contrato que toda tool do AgentLoop deve implementar."""

    # Nome único usado pelo LLM para chamar a tool (ex: "file_reader")
    name: str

    # Descrição para o LLM saber quando e como usar esta tool
    description: str

    @abstractmethod
    async def execute(self, conversation_id: str, user_id: str = "default_user", **kwargs: Any) -> Any:
        """Executa a tool com os parâmetros extraídos do texto do LLM.

        Args:
            conversation_id: ID da conversa atual para persistência se necessário.
            **kwargs: Parâmetros extraídos do "Action Input:" no formato JSON.

        Returns:
            String com o resultado da execução (Observation).
        """
        ...
