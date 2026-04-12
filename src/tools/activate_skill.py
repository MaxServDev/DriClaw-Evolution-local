"""
src/tools/activate_skill.py — DriClaw
Implementa a tool para ativação dinâmica de skills (Discovery Mode).
"""
import logging

from src.skills.skill_loader import SkillLoader

from .base_tool import BaseTool

logger = logging.getLogger(__name__)

class ActivateSkillTool(BaseTool):
    """
    Tool que permite ao agente carregar instruções detalhadas de uma habilidade sob demanda.
    Essencial para a 'Revelação Progressiva' da v3.2.
    """
    name = "activate_skill"
    description = "Carrega as instruções detalhadas de uma habilidade específica do catálogo. Use quando o pedido do usuário exigir uma habilidade que você ainda não 'carregou'. Parâmetro: 'skill_name'."

    def __init__(self, loader: SkillLoader):
        self._loader = loader

    async def execute(self, conversation_id: str, skill_name: str = "", **kwargs) -> str:
        if not skill_name:
            return "Erro: Você precisa informar o nome da skill que deseja ativar no parâmetro 'skill_name'."

        skill_name = skill_name.lower().strip()

        # Hot-reload: garantimos que pegamos a versão mais atualizada
        skills = self._loader.load_all()

        target_skill = next((s for s in skills if s["name"] == skill_name), None)

        if not target_skill:
            available = [s["name"] for s in skills]
            return f"Erro: Skill '{skill_name}' não encontrada. Disponíveis: {', '.join(available)}."

        # Retorna o conteúdo da skill envolto em tags estruturadas (Item 4 do Roadmap v3.2)
        instructions = target_skill.get("content", "")
        metadata = {
            "author": target_skill.get("author", "Dri"),
            "version": target_skill.get("version", "1.0"),
            "allowed-tools": target_skill.get("required_tools", [])
        }

        logger.info(f"[ActivateSkillTool] Skill '{skill_name}' ativada com sucesso.")

        return (
            f"<skill_notifications>\n"
            f"Atenção: Você agora ativou as instruções detalhadas da skill '{skill_name}'.\n"
            f"</skill_notifications>\n\n"
            f"<skill_instructions name='{skill_name}' author='{metadata['author']}' version='{metadata['version']}'>\n"
            f"{instructions}\n"
            f"</skill_instructions>\n\n"
            f"Instruções carregadas. Agora você PODE usar as ferramentas listadas na skill: {metadata['allowed-tools']}. "
            f"Continue seu raciocínio (Thought)."
        )
