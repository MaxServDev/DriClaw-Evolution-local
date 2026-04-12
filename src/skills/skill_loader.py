"""
src/skills/skill_loader.py — DriClaw
Carrega todas as Skills disponíveis em SKILLS_DIR.
Cada skill é uma subpasta com um arquivo SKILL.md contendo frontmatter YAML + instruções.

Formato esperado de SKILL.md:
---
name: nome-da-skill
description: Descrição curta usada pelo SkillRouter
author: DriClaw
---
# Instruções
Conteúdo markdown com as instruções da skill...
"""
import logging
from pathlib import Path
from typing import Any

import yaml

import config

logger = logging.getLogger(__name__)

SKILL_FILENAME = "SKILL.md"


class SkillLoader:
    """Lê e indexa todos as Skills do diretório SKILLS_DIR.
    Suporta hot-reload: chamar load_all() a qualquer momento relê o disco.
    """

    def load_all(self) -> list[dict[str, Any]]:
        """Varre SKILLS_DIR e retorna lista de skills com metadados + conteúdo + scripts.

        Returns:
            Lista de dicts com keys: name, description, author, content, path, scripts, required_tools.
            Lista vazia se o diretório não existir ou não houver skills válidas.
        """
        skills_dir = Path(config.SKILLS_DIR)

        if not skills_dir.exists():
            logger.warning(f"[SkillLoader] SKILLS_DIR não encontrado: {skills_dir}")
            return []

        skills: list[dict[str, Any]] = []
        for entry in sorted(skills_dir.iterdir()):
            if entry.is_dir():
                skill_file = entry / SKILL_FILENAME
                if skill_file.exists():
                    # Passamos o diretório da skill para coletar scripts secundários
                    parsed = self._parse(entry)
                    if parsed:
                        skills.append(parsed)

        logger.info(f"[SkillLoader] {len(skills)} skill(s) carregada(s): "
                    f"{[s['name'] for s in skills]}")
        return skills

    def _parse(self, skill_dir: Path) -> dict[str, Any] | None:
        """Parseia frontmatter YAML + corpo de um SKILL.md + scripts/."""
        skill_file = skill_dir / SKILL_FILENAME
        try:
            raw = skill_file.read_text(encoding="utf-8")
        except OSError as exc:
            logger.error(f"[SkillLoader] Erro ao ler {skill_file}: {exc}")
            return None

        if not raw.startswith("---"):
            logger.warning(f"[SkillLoader] {skill_file} sem frontmatter YAML — ignorado.")
            return None

        parts = raw.split("---", 2)
        if len(parts) < 3:
            logger.warning(f"[SkillLoader] {skill_file} frontmatter mal formado — ignorado.")
            return None

        try:
            meta: dict[str, Any] = yaml.safe_load(parts[1]) or {}
        except yaml.YAMLError as exc:
            logger.error(f"[SkillLoader] YAML inválido em {skill_file}: {exc}")
            return None

        if "name" not in meta or "description" not in meta:
            logger.warning(f"[SkillLoader] {skill_file} sem 'name' ou 'description' — ignorado.")
            return None

        # Suporte ao padrão AgentSkills.io: allowed-tools (novo) ou required_tools (antigo)
        allowed_tools = meta.get("allowed-tools") or meta.get("required_tools") or []

        # Coleta metadados extras do bloco 'metadata' se existir
        metadata_block = meta.get("metadata", {})
        author = meta.get("author") or metadata_block.get("author", "desconhecido")
        version = meta.get("version") or metadata_block.get("version", "1.0")
        keywords = metadata_block.get("keywords", [])

        skill_name = str(meta["name"]).lower().replace("_", "-")
        is_public = meta.get("is_public", False)

        return {
            "name": skill_name,
            "description": str(meta["description"]),
            "author": str(author),
            "version": str(version),
            "is_public": is_public,
            "required_tools": allowed_tools, # Mantemos a chave interna mas aceitamos o nome oficial
            "allowed-tools": allowed_tools,  # Novo standard (AgentSkills.io)
            "metadata": {
                "keywords": keywords,
                "author": author,
                "version": version,
            },
            "content": parts[2].strip(),
            "path": str(skill_file),
            "scripts": self._find_scripts(skill_dir), # Localiza scripts Python da Skill
            "resources": self._find_resources(skill_dir), # Localiza referências e assets (v3.2)
            "is_valid": self._validate_health(meta, skill_file) # Governança (v3.2)
        }

    def _validate_health(self, meta: dict, skill_file: Path) -> bool:
        """Validação de Governança (v3.2): Garante que a skill tem o mínimo necessário."""
        required = ["name", "description"]
        for field in required:
            if field not in meta:
                logger.error(f"[Governance] Skill {skill_file.parent.name} está sem o campo obrigatório: {field}")
                return False

        # Alerta se não houver autor ou versão no novo padrão
        if "metadata" not in meta:
            logger.warning(f"[Governance] Skill {skill_file.parent.name} não usa o bloco 'metadata' padrão v3.2.")

        return True

    def _find_resources(self, skill_dir: Path) -> dict[str, list[str]]:
        """Localiza arquivos em references/ e assets/ (v3.2)."""
        resources = {"references": [], "assets": []}
        for res_type in resources.keys():
            res_path = skill_dir / res_type
            if res_path.exists() and res_path.is_dir():
                resources[res_type] = [f.name for f in res_path.iterdir() if f.is_file()]
        return resources

    def _find_scripts(self, skill_dir: Path) -> dict[str, str]:
        """Varre a subpasta scripts/ e carrega o código fonte."""
        scripts_dir = skill_dir / "scripts"
        scripts = {}
        if scripts_dir.exists() and scripts_dir.is_dir():
            for script_file in scripts_dir.glob("*.py"):
                try:
                    scripts[script_file.name] = script_file.read_text(encoding="utf-8")
                except Exception as e:
                    logger.warning(f"[SkillLoader] Falha ao carregar script {script_file.name}: {e}")
        return scripts
