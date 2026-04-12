import json
import logging
from typing import Any

from src.memory.knowledge_repo import KnowledgeRepository

from .base_tool import BaseTool

logger = logging.getLogger(__name__)

class ManageMemoryTool(BaseTool):
    """Ferramenta para a Dri salvar preferências do usuário e regras na Memória de Longo Prazo (knowledge_base)."""

    name = "manage_memory"
    description = (
        "MEMÓRIA DE LONGO PRAZO: Permite buscar, salvar ou apagar conhecimentos permanentes do usuário. "
        "Ação obrigatória sempre que o usuário pedir para você 'lembrar', 'anotar para o futuro' ou registrar uma 'preferência'. "
        "O parâmetro 'action' DEVE ser: 'salvar', 'buscar', 'listar_categorias' ou 'apagar'.\n"
        "- Para 'salvar': passe 'category' (ex: user_prefs, core_rules) e 'content' (a anotação em si).\n"
        "- Para 'buscar': passe 'query' (termo de busca) ou 'category' (opcional).\n"
        "- Para 'apagar': passe 'record_id' da memória.\n"
        "- Para 'listar_categorias': não passe nada."
    )

    def __init__(self) -> None:
        self._repo = KnowledgeRepository()

    async def execute(self, conversation_id: str, user_id: str = "default_user", **kwargs: Any) -> Any:
        action = kwargs.get("action")

        if not action:
            return "Erro: O parâmetro 'action' é obrigatório ('salvar', 'buscar', 'listar_categorias', 'apagar')."

        try:
            if action == "salvar":
                category = kwargs.get("category", "user_prefs")
                content = kwargs.get("content")
                if not content:
                    return "Erro: parâmetro 'content' obrigatório para 'salvar'."

                record_id = await self._repo.add_knowledge(
                    user_id=user_id,
                    category=category,
                    content=content,
                    metadata=json.dumps({"source": "dri_agent", "user_id": user_id})
                )
                return f"Memória de Longo Prazo guardada com sucesso! \nCategoria: {category}\nID: {record_id}\nConteúdo: {content}"

            elif action == "buscar":
                query = kwargs.get("query", "")
                category = kwargs.get("category", "")
                results = await self._repo.search_knowledge(user_id=user_id, query=query, category=category)
                if not results:
                    return f"Nenhuma memória encontrada para a busca '{query}' na categoria '{category}'."

                # Formata a resposta
                out = [f"### Resumo da Memória Permanente (Total: {len(results)})"]
                for i, r in enumerate(results, 1):
                    out.append(f"{i}. [ID: {r['id']} | Categ: {r['category']}]\n   Data: {r['created_at']}\n   Texto: {r['content']}")
                return "\n".join(out)

            elif action == "listar_categorias":
                cats = await self._repo.list_categories(user_id=user_id)
                return "Categorias de Memória de Longo Prazo disponíveis: " + ", ".join(cats) if cats else "Nenhuma categoria cadastrada ainda."

            elif action == "apagar":
                record_id = kwargs.get("record_id")
                if not record_id:
                    return "Erro: parâmetro 'record_id' obrigatório para 'apagar'."

                success = await self._repo.delete_knowledge(user_id=user_id, record_id=record_id)
                if success:
                    return f"Memória ID {record_id} apagada permanentemente do conhecimento do bot."
                return f"Erro: Memória ID {record_id} não encontrada."

            else:
                return f"Erro: action '{action}' desconhecida. Use: 'salvar', 'buscar', 'listar_categorias' ou 'apagar'."

        except Exception as e:
            logger.error(f"[ManageMemoryTool] Erro interno: {e}")
            return f"Erro ao acessar Memória de Longo Prazo: {str(e)}"
