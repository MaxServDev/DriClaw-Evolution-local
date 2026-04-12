from unittest.mock import AsyncMock, MagicMock

import pytest

from src.core.agent_controller import AgentController
from src.interface.whatsapp_input import ParsedMessage
from src.tools.base_tool import BaseTool
from src.tools.tool_registry import ToolRegistry


class DummyTool(BaseTool):
    def __init__(self, name: str):
        self.name = name
        self.description = f"Tool {name}"

    async def execute(self, **kwargs):
        return kwargs


def make_controller() -> tuple[AgentController, ToolRegistry, MagicMock, MagicMock]:
    provider = MagicMock()
    registry = ToolRegistry()
    for tool_name in (
        "vision_analysis",
        "file_generator",
        "public_tool",
        "private_tool",
    ):
        registry.register(DummyTool(tool_name))

    memory = MagicMock()
    memory.get_context = AsyncMock(return_value=("conv-1", []))
    memory.save_user_message = AsyncMock()
    memory.save_assistant_message = AsyncMock()
    memory.clear_history = AsyncMock()
    memory.purge_last_user_message = AsyncMock()
    memory.add_system_notice = AsyncMock()

    output = MagicMock()
    output.send = AsyncMock()
    output.send_local_media = AsyncMock()
    output.send_file = AsyncMock()
    output.send_error = AsyncMock()

    controller = AgentController(
        provider=provider,
        registry=registry,
        memory=memory,
        output=output,
    )
    return controller, registry, memory, output


@pytest.mark.asyncio
async def test_handle_slash_reset_limpa_memoria_e_responde(monkeypatch):
    controller, _, memory, output = make_controller()
    message = ParsedMessage(
        user_id="5562999990000",
        remote_jid="5562999990000@s.whatsapp.net",
        text="/reset",
    )
    fake_user_repo = MagicMock()
    fake_user_repo.get_user = AsyncMock(
        return_value={"name": "Admin", "is_admin": 1, "is_active": 1}
    )

    import src.memory.user_repo as user_repo_module

    monkeypatch.setattr(user_repo_module, "UserRepository", lambda: fake_user_repo)
    controller._loader.load_all = MagicMock(return_value=[])
    controller._router.route = AsyncMock(side_effect=AssertionError("nao deveria rotear"))

    await controller.handle(message)

    memory.get_context.assert_awaited_once_with("5562999990000")
    memory.save_user_message.assert_awaited_once_with(
        "conv-1",
        "5562999990000",
        "/reset",
    )
    memory.clear_history.assert_awaited_once_with("conv-1")
    output.send.assert_awaited_once()
    sent_args = output.send.await_args.args
    assert sent_args[0] == "5562999990000@s.whatsapp.net"
    assert "Memória limpa" in sent_args[1]


@pytest.mark.asyncio
async def test_handle_guest_filtra_skills_publicas_e_registry(monkeypatch):
    controller, _, memory, output = make_controller()
    message = ParsedMessage(
        user_id="5562999990000",
        remote_jid="5562999990000@s.whatsapp.net",
        text="quero ajuda",
    )
    fake_user_repo = MagicMock()
    fake_user_repo.get_user = AsyncMock(
        return_value={"name": "Convidado", "is_admin": 0, "is_active": 1}
    )
    public_skill = {
        "name": "public-skill",
        "description": "Skill pública",
        "is_public": True,
        "allowed-tools": ["public_tool"],
        "required_tools": ["public_tool"],
        "content": "",
    }
    private_skill = {
        "name": "private-skill",
        "description": "Skill privada",
        "is_public": False,
        "allowed-tools": ["private_tool"],
        "required_tools": ["private_tool"],
        "content": "",
    }
    captured = {}
    fake_loop = MagicMock()
    fake_loop._extra_instructions = ""
    fake_loop.run = AsyncMock(return_value=("Resposta final", False))

    async def fake_route(text, skills, recent_history=None):
        captured["routed_skill_names"] = [skill["name"] for skill in skills]
        captured["recent_history"] = recent_history
        return public_skill

    def fake_build(skill, provider, global_registry, all_skills=None):
        captured["registry_prompt"] = global_registry.list_for_prompt()
        captured["all_skills"] = [skill["name"] for skill in all_skills or []]
        return fake_loop

    import src.memory.user_repo as user_repo_module

    monkeypatch.setattr(user_repo_module, "UserRepository", lambda: fake_user_repo)
    controller._loader.load_all = MagicMock(return_value=[public_skill, private_skill])
    controller._router.route = AsyncMock(side_effect=fake_route)
    controller._executor.build = MagicMock(side_effect=fake_build)

    await controller.handle(message)

    assert captured["routed_skill_names"] == ["public-skill"]
    assert captured["all_skills"] == ["public-skill"]
    assert "public_tool" in captured["registry_prompt"]
    assert "private_tool" not in captured["registry_prompt"]
    memory.save_assistant_message.assert_awaited_once_with(
        "conv-1",
        "5562999990000",
        "Resposta final",
    )
    output.send.assert_awaited_once_with(
        "5562999990000@s.whatsapp.net",
        "Resposta final",
        as_audio=False,
    )


@pytest.mark.asyncio
async def test_handle_reset_vindo_do_agent_loop_limpa_historico(monkeypatch):
    controller, _, memory, output = make_controller()
    message = ParsedMessage(
        user_id="5562999990000",
        remote_jid="5562999990000@s.whatsapp.net",
        text="continuar",
    )
    fake_user_repo = MagicMock()
    fake_user_repo.get_user = AsyncMock(
        return_value={"name": "Admin", "is_admin": 1, "is_active": 1}
    )
    skill = {
        "name": "geral",
        "description": "Skill geral",
        "is_public": True,
        "allowed-tools": [],
        "required_tools": [],
        "content": "",
    }
    fake_loop = MagicMock()
    fake_loop._extra_instructions = ""
    fake_loop.run = AsyncMock(return_value=("Resposta com reset", True))

    import src.memory.user_repo as user_repo_module

    monkeypatch.setattr(user_repo_module, "UserRepository", lambda: fake_user_repo)
    controller._loader.load_all = MagicMock(return_value=[skill])
    controller._router.route = AsyncMock(return_value=skill)
    controller._executor.build = MagicMock(return_value=fake_loop)

    await controller.handle(message)

    memory.clear_history.assert_awaited_once_with("conv-1")
    memory.save_assistant_message.assert_not_awaited()
    output.send.assert_awaited_once_with(
        "5562999990000@s.whatsapp.net",
        "Resposta com reset",
        as_audio=False,
    )
