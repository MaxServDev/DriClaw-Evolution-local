import logging
from typing import Any

from src.core.agent_loop import AgentLoop
from src.providers.base_provider import ILlmProvider
from src.tools.tool_registry import ToolRegistry

logger = logging.getLogger(__name__)

class SkillExecutor:
    """
    Fábrica de execução. Ela compila as `content` da Skill escolhida
    e devolve o AgentLoop devidamente contextualizado próprio para rodar na Persona.
    """

    def build(
        self,
        skill: dict[str, Any] | None,
        provider: ILlmProvider,
        global_registry: ToolRegistry,
        all_skills: list[dict[str, Any]] = None
    ) -> AgentLoop:
        """Configura e retorna um AgentLoop moldado com as restrições da Skill."""

        base_instructions = ""
        registry = global_registry
        skill_name = skill.get("name", "Geral") if skill else "Geral"

        # 1. Modo Discovery (Geral): Injeta catálogo de todas as skills
        discovery_info = ""
        if skill_name.lower() == "geral" and all_skills:
            discovery_info = "\n\n=== CATÁLOGO DE SKILLS DISPONÍVEIS (Discovery Mode) ===\n"
            discovery_info += "Você pode ativar qualquer uma destas skills usando a tool 'activate_skill'.\n"
            for s in all_skills:
                # Não lista a própria geral no catálogo de ativação
                if s["name"] != "geral":
                    discovery_info += f"- {s['name']}: {s['description']}\n"
            discovery_info += "======================================================\n"

        if skill:
            name = skill_name.upper()
            content = skill.get("content", "")
            scripts = skill.get("scripts", {})
            required_tools = skill.get("required_tools", [])

            # 2. Abilities: Filtragem dinâmica de ferramentas (Apenas para skills específicas)
            # Se for 'geral', mantemos o global_registry (acesso total para descoberta)
            if required_tools and skill_name.lower() != "geral":
                logger.info(f"[SkillExecutor] Filtrando ferramentas para a skill {name}: {required_tools}")
                registry = global_registry.filter(required_tools)

            # 3. Scripts: Injeção de procedimentos (How-to)
            scripts_instructions = ""
            if scripts:
                scripts_instructions = "\n\n=== SCRIPTS/PROCEDIMENTOS DISPONÍVEIS ===\n"
                for s_name, s_code in scripts.items():
                    scripts_instructions += f"--- SCRIPT: {s_name} ---\n{s_code}\n"

            # 4. Prompt de Persona com Wrapping Estruturado (v3.2)
            base_instructions = (
                f"<skill_instructions name='{skill_name}'>\n"
                f"{content}"
                f"{scripts_instructions}\n"
                f"</skill_instructions>"
                f"{discovery_info}"
            )
        else:
            logger.warning("[SkillExecutor] Nenhuma skill válida recebida. Usando Engine Padrão Vazia.")
            base_instructions = discovery_info # Pelo menos o catálogo se disponível

        return AgentLoop(
            provider=provider,
            registry=registry,
            extra_instructions=base_instructions,
            skill_name=skill_name
        )
