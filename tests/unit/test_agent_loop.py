"""
tests/unit/test_agent_loop.py — DriClaw
Testes do AgentLoop com LLM mockado (sem chamadas reais à API).
Cobre: resposta direta, tool call, tool não encontrada, MAX_ITERATIONS.
"""
from unittest.mock import AsyncMock, MagicMock

from src.core.agent_loop import AgentLoop
from src.tools.base_tool import BaseTool
from src.tools.tool_registry import ToolRegistry


# ---------------------------------------------------------------------------
# Helpers e Fixtures
# ---------------------------------------------------------------------------

def make_provider(response: str) -> MagicMock:
    """Cria um provider mockado que retorna sempre a mesma resposta."""
    provider = MagicMock()
    provider.complete = AsyncMock(return_value=response)
    return provider


def make_registry(*tools: BaseTool) -> ToolRegistry:
    """Cria um ToolRegistry com as tools fornecidas."""
    registry = ToolRegistry()
    for tool in tools:
        registry.register(tool)
    return registry


class EchoTool(BaseTool):
    """Tool de teste que devolve o texto recebido no parâmetro 'text'."""
    name = "echo"
    description = "Repete o texto fornecido. Parâmetro: text (string)."

    async def execute(self, **kwargs: str) -> str:
        return kwargs.get("text", "")


class FailingTool(BaseTool):
    """Tool de teste que sempre lança uma exceção."""
    name = "failing_tool"
    description = "Ferramenta que falha propositalmente."

    async def execute(self, **kwargs: str) -> str:
        raise RuntimeError("Erro intencional de teste")


# ---------------------------------------------------------------------------
# Testes: resposta direta (sem tools)
# ---------------------------------------------------------------------------

async def test_resposta_direta_com_answer():
    """AgentLoop deve retornar a resposta quando LLM responde com 'Answer:'."""
    provider = make_provider("Thought: sei a resposta.\nAnswer: Olá! Posso te ajudar.")
    loop = AgentLoop(provider=provider, registry=make_registry())

    result, _ = await loop.run([{"role": "user", "content": "Oi"}])
    assert result == "Olá! Posso te ajudar."


async def test_resposta_sem_formato_react():
    """AgentLoop deve retornar o texto bruto se o LLM não usar o formato ReAct."""
    provider = make_provider("Aqui está minha resposta direta sem formatação.")
    loop = AgentLoop(provider=provider, registry=make_registry())

    result, _ = await loop.run([{"role": "user", "content": "Oi"}])
    assert "resposta direta" in result


async def test_resposta_sem_react_com_tag_sistema_forca_correcao():
    """Resposta livre com [SISTEMA_...] deve forçar nova iteração em ReAct."""
    provider = MagicMock()
    provider.complete = AsyncMock(side_effect=[
        "Tudo certo!\n[SISTEMA_SEND_FILE:pdf_gerado.pdf]",
        "Answer: Não consegui gerar arquivo sem usar a tool. Vou executar corretamente.",
    ])
    loop = AgentLoop(provider=provider, registry=make_registry())

    result, _ = await loop.run([{"role": "user", "content": "gera pdf"}])
    assert "executar corretamente" in result
    assert provider.complete.call_count == 2


# ---------------------------------------------------------------------------
# Testes: tool call
# ---------------------------------------------------------------------------

async def test_executa_tool_e_retorna_answer():
    """AgentLoop deve executar uma tool e usar a Observation para resposta final."""
    # Primeira chamada: LLM pede a tool. Segunda: LLM dá a resposta final.
    provider = MagicMock()
    provider.complete = AsyncMock(side_effect=[
        'Thought: preciso usar echo.\nAction: echo\nAction Input: {"text": "teste"}',
        "Thought: recebi a observação.\nAnswer: A tool retornou: teste",
    ])

    loop = AgentLoop(provider=provider, registry=make_registry(EchoTool()))
    result, _ = await loop.run([{"role": "user", "content": "use a tool echo"}])

    assert "teste" in result
    assert provider.complete.call_count == 2


async def test_tool_nao_encontrada_gera_observation_de_erro():
    """AgentLoop deve adicionar Observation de erro quando tool não está no registry."""
    provider = MagicMock()
    provider.complete = AsyncMock(side_effect=[
        'Action: tool_inexistente\nAction Input: {"x": "1"}',
        "Answer: tool não encontrada, mas ok.",
    ])

    loop = AgentLoop(provider=provider, registry=make_registry())
    result, _ = await loop.run([{"role": "user", "content": "teste"}])

    assert result == "tool não encontrada, mas ok."


async def test_tool_com_excecao_gera_observation_de_erro():
    """AgentLoop deve capturar exceções de tools e continuar o loop."""
    provider = MagicMock()
    provider.complete = AsyncMock(side_effect=[
        'Action: failing_tool\nAction Input: {}',
        "Answer: A tool falhou mas continuei.",
    ])

    loop = AgentLoop(provider=provider, registry=make_registry(FailingTool()))
    result, _ = await loop.run([{"role": "user", "content": "teste"}])

    assert "falhou" in result.lower() or result == "A tool falhou mas continuei."


# ---------------------------------------------------------------------------
# Testes: MAX_ITERATIONS
# ---------------------------------------------------------------------------

async def test_max_iterations_retorna_fallback():
    """AgentLoop deve retornar mensagem de fallback ao atingir MAX_ITERATIONS."""
    # LLM nunca responde com "Answer:" — entra em loop infinito de tools
    provider = make_provider('Action: echo\nAction Input: {"text": "loop"}')
    loop = AgentLoop(provider=provider, registry=make_registry(EchoTool()))

    result, _ = await loop.run([{"role": "user", "content": "loop"}])
    assert "⚠️" in result  # Mensagem de fallback com warning


# ---------------------------------------------------------------------------
# Testes: ToolRegistry
# ---------------------------------------------------------------------------

def test_tool_registry_list_for_prompt_vazio():
    """list_for_prompt sem tools deve retornar mensagem adequada."""
    registry = ToolRegistry()
    result = registry.list_for_prompt()
    assert result == "(nenhuma ferramenta disponível)"


def test_tool_registry_list_for_prompt_com_tools():
    """list_for_prompt com tools deve incluir nome e descrição."""
    registry = make_registry(EchoTool())
    result = registry.list_for_prompt()
    assert "echo" in result
    assert "Repete o texto" in result
