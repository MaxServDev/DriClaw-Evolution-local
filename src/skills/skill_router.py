import logging
from typing import Any

from src.providers.base_provider import ILlmProvider

logger = logging.getLogger(__name__)

class SkillRouter:
    """
    Analisa a próxima mensagem do usuário e o repositório de skills disponíveis 
    para decidir qual "Persona" responderá essa mensagem.
    Usa matching de keywords como fast-path antes de consultar o LLM.
    """

    def __init__(self, provider: ILlmProvider):
        self._provider = provider

    async def route(
        self,
        message: str,
        skills: list[dict[str, Any]],
        recent_history: list[dict] | None = None,
    ) -> dict[str, Any] | None:
        """
        Consulta o Gemini/DeepSeek para classificar e determinar a skill
        mais apropriada à mensagem recebida.

        Estratégia:
        1. Fast-path: Busca por keywords específicas de cada skill
        2. Fallback: Se nenhuma keyword matches, usa LLM para decidir
        3. Safety: Se LLM falha, retorna 'geral'
        """
        if not skills:
            logger.warning("[SkillRouter] Nenhuma skill disponível para rotear.")
            return None

        # Fallback único
        if len(skills) == 1:
            return skills[0]

        # ETAPA 1: Fast-path com matching de keywords
        matched_skill = self._keyword_match(message, skills)
        if matched_skill:
            logger.info(f"[SkillRouter] Keyword match encontrado: {matched_skill.get('name')}")
            return matched_skill

        # Monta um inventário enxuto (só o core para poupar input tokens)
        inventory = []
        for s in skills:
            name = str(s.get("name", "")).strip().lower()
            desc = str(s.get("description", "")).strip()
            inventory.append(f"- ID: {name} | Descrição: {desc}")

        inventory_text = "\n".join(inventory)

        # Contexto conversacional (últimas msgs)
        context_block = ""
        if recent_history:
            ctx_lines = []
            for msg in recent_history:
                role = msg.get("role", "user")
                text = msg.get("content", "")[:200]
                ctx_lines.append(f"[{role}]: {text}")
            context_block = (
                "\n\nCONTEXTO CONVERSACIONAL "
                "(últimas mensagens):\n"
                + "\n".join(ctx_lines)
                + "\n\nUse este contexto para entender "
                "a intenção da mensagem atual."
            )

        # Instrução cirúrgica JSON-Only
        system_prompt = (
            "Você é um Roteador de Módulos NLP. Sua única função é analisar a "
            "intenção da mensagem do usuário e escolher QUAL módulo deve respondê-la.\n\n"
            "Escolha ESTRITAMENTE um dos IDs listados abaixo que melhor se adequa:\n"
            f"{inventory_text}\n\n"
            "Retorne APENAS um JSON válido no seguinte formato exato, sem markdown, sem explicações, sem backticks:\n"
            '{"skill_id": "id_escolhido"}\n\n'
            "Se nenhuma se encaixar na mensagem ou se a mensagem for ambígua, escolha o módulo mais genérico (geralmente aquele cuja descrição abraça tudo)."
            f"{context_block}"
        )

        try:
            # Requisita classificação "Zero-Shot" do provedor ativo.
            # Truncamos a mensagem para evitar estourar tokens se for um documento gigante
            preview = message[:1000]
            raw_response = await self._provider.complete(
                [{"role": "user", "content": preview}],
                system_prompt
            )

            # Limpa formatações Markdown invasivas com segurança
            import json
            import re

            clean_json = re.sub(r'```(?:json)?|```', '', raw_response).strip()
            result = json.loads(clean_json)
            chosen_id = result.get("skill_id", "").lower()

            logger.info(f"[SkillRouter] LLM Escolheu Rota: {chosen_id}")

            for skill in skills:
                if skill.get("name", "").lower() == chosen_id:
                    return skill
        except Exception as exc:
            logger.error(f"[SkillRouter] Falha ao consultar Rota na rede LLM: {exc}")

        # Fallback de Segurança
        logger.warning("[SkillRouter] Retornando fallback padrão iterativo")
        for skill in skills:
            if skill.get("name", "").lower() == "geral":
                return skill

        return skills[0]

    def _keyword_match(self, message: str, skills: list[dict[str, Any]]) -> dict[str, Any] | None:
        """
        Fast-path: Busca por keywords específicas de cada skill.
        Retorna a skill se encontrar match de keywords, caso contrário None.
        """
        message_lower = message.lower()

        # Score de confiança mínimo para fazer match (0-1)
        # Reduzido para 0.15 pois uma ou duas keywords relevantes já indicam intent claro
        MIN_CONFIDENCE = 0.15

        best_match = None
        best_score = 0

        for skill in skills:
            score = self._calculate_skill_score(message_lower, skill)

            if score > best_score:
                best_score = score
                best_match = skill

        # Retorna skill apenas se score for acima do threshold
        if best_score >= MIN_CONFIDENCE:
            return best_match

        return None

    def _calculate_skill_score(self, message_lower: str, skill: dict[str, Any]) -> float:
        """
        Calcula um score de 0-1 indicando o quão bem a mensagem matches a skill.
        Considera description, keywords do metadata, e name.
        """
        score = 0.0

        skill_name = skill.get("name", "").lower()
        description = skill.get("description", "").lower()
        metadata = skill.get("metadata", {})
        keywords = metadata.get("keywords", [])

        # 1. Skill name matching (highest weight)
        if skill_name in message_lower or message_lower in skill_name:
            score += 0.5

        # 2. Keyword matching from metadata (increased weight)
        if keywords:
            keyword_matches = 0
            for keyword in keywords:
                keyword_lower = str(keyword).lower()
                if keyword_lower in message_lower:
                    keyword_matches += 1

            if keyword_matches > 0:
                # Cada keyword match adiciona 0.25, mas máximo 0.5
                score += min(0.5, keyword_matches * 0.25)

        # 3. Description matching (lower weight)
        description_words = description.split()
        matching_desc_words = sum(1 for word in description_words if len(word) > 3 and word in message_lower)
        if matching_desc_words > 0:
            score += min(0.2, matching_desc_words * 0.05)

        logger.debug(f"[SkillRouter._calculate_skill_score] Skill '{skill_name}' score: {score:.2f}")

        return score
