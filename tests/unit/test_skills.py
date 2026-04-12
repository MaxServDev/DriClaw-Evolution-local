import pytest
import config

from src.skills.skill_loader import SkillLoader
from src.skills.skill_router import SkillRouter
from src.skills.skill_executor import SkillExecutor
from src.providers.base_provider import ILlmProvider
from src.tools.tool_registry import ToolRegistry

# Mock Provider
class DummyProvider(ILlmProvider):
    async def complete(self, messages, system_prompt, **kwargs) -> str:
        return "Answer: OK"

@pytest.fixture
def temp_skills_dir(tmp_path, monkeypatch):
    skills_dir = tmp_path / ".agents" / "skills"

    # Fake skill 1: geral
    geral_dir = skills_dir / "geral"
    geral_dir.mkdir(parents=True)
    with open(geral_dir / "SKILL.md", "w", encoding="utf-8") as f:
        f.write("---\nname: Geral\ndescription: Skill default\nauthor: Teste\n---\n# InstruÃ§Ã£o Geral\nSeja educado.")

    # Fake skill 2: dev
    dev_dir = skills_dir / "dev"
    dev_dir.mkdir(parents=True)
    with open(dev_dir / "SKILL.md", "w", encoding="utf-8") as f:
        f.write("---\nname: Developer\ndescription: Escreve cÃ³digo\n---\n# Dev Mode\nCÃ³digo limpo apenas.")

    # Patch the config directory location to our mock tmp folder
    monkeypatch.setattr(config, "SKILLS_DIR", str(skills_dir))

    return skills_dir

def test_skill_loader(temp_skills_dir):
    loader = SkillLoader()
    skills = loader.load_all()

    assert len(skills) == 2
    # Skill loader loads alphabetically by folder name, 'dev' then 'geral'
    names = [s["name"] for s in skills]
    assert "geral" in names
    assert "developer" in names

    geral_skill = next(s for s in skills if s["name"] == "geral")
    assert geral_skill["author"] == "Teste"
    assert "Seja educado." in geral_skill["content"]

@pytest.mark.asyncio
async def test_skill_router(temp_skills_dir):
    loader = SkillLoader()
    skills = loader.load_all()

    router = SkillRouter(provider=DummyProvider())
    skill = await router.route("Manda aÃ­", skills)

    # Como a 'geral' existe, ele deve retornar ela (case-insensitive find) na v1.0
    assert skill is not None
    assert skill["name"] == "geral"

def test_skill_executor(temp_skills_dir):
    loader = SkillLoader()
    skills = loader.load_all()
    dev_skill = next(s for s in skills if s["name"] == "developer")

    registry = ToolRegistry()
    executor = SkillExecutor()
    loop = executor.build(dev_skill, DummyProvider(), registry)

    assert loop is not None
    # Verifica se a string extra_instructions foi populada com o corpo do dev skill
    assert "Dev Mode" in loop._extra_instructions
    assert "<skill_instructions name='developer'>" in loop._extra_instructions
