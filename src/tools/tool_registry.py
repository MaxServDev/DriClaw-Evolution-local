"""
src/tools/tool_registry.py — DriClaw
Registry Pattern: repositório central de todas as tools disponíveis para o AgentLoop.
"""
import logging

from .base_tool import BaseTool

logger = logging.getLogger(__name__)


class ToolRegistry:
    """Registro central de tools. O AgentLoop usa este registry para executar ações."""

    def __init__(self) -> None:
        self._tools: dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        """Registra uma tool. Sobrescreve se o nome já existir."""
        self._tools[tool.name] = tool
        logger.info(f"[ToolRegistry] Tool registrada: {tool.name}")

    def get(self, name: str) -> BaseTool | None:
        """Retorna a tool pelo nome, ou None se não existir."""
        return self._tools.get(name)

    def list_for_prompt(self) -> str:
        """Retorna string formatada das tools disponíveis para injetar no system prompt."""
        if not self._tools:
            return "(nenhuma ferramenta disponível)"
        return "\n".join(
            f"- {tool.name}: {tool.description}"
            for tool in self._tools.values()
        )

    @property
    def is_empty(self) -> bool:
        return len(self._tools) == 0

    def filter(self, required_names: list[str]) -> "ToolRegistry":
        """Cria e retorna um novo Registry contendo apenas as ferramentas solicitadas."""
        new_registry = ToolRegistry()
        for name in required_names:
            tool = self.get(name.strip())
            if tool:
                new_registry.register(tool)
            else:
                logger.warning(f"[ToolRegistry] Tentativa de filtrar tool inexistente: {name}")
        return new_registry

