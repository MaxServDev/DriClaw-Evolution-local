import json
import logging

from src.memory.knowledge_repo import KnowledgeRepository
from src.memory.message_repo import MessageRepository
from src.providers.base_provider import ILlmProvider

logger = logging.getLogger(__name__)

class KnowledgeExtractor:
    """Motor que lê as mensagens recentes e cria resumos consolidados na Memória de Longo Prazo."""

    def __init__(self, provider: ILlmProvider):
        self._provider = provider
        self._msg_repo = MessageRepository()
        self._knowledge_repo = KnowledgeRepository()

    async def distill_conversation(self, conversation_id: str, user_id: str) -> str:
        """Lê o histórico da conversa e destila conhecimentos importantes para a tabela knowledge_base."""
        logger.info(f"[KnowledgeExtractor] Iniciando extração para {user_id}...")

        # Pega as últimas 50 mensagens como contexto
        messages = await self._msg_repo.get_recent(conversation_id, limit=50)

        if not messages or len(messages) < 3:
            return "Histórico muito curto para extração."

        # Prepara o prompt de extração
        prompt = (
            "Você é o subsystem de Long-Term Memory de uma assistente executiva. "
            "Abaixo está o histórico recente da conversa. Sua tarefa é ler a conversa "
            "e extrair APENAS preferências, dados permanentes, regras de usuário, "
            "insights comportamentais e fatos cruciais em formato JSON. "
            "Se não houver NADA importante a ser fixado a longo prazo, retorne um array vazio.\n\n"
            "Formato esperado:\n"
            "[\n"
            "  {\n"
            "    \"category\": \"(ex: Family, Work, Health, Preferences, Development, User_Info, Dri_Project_Improvements)\",\n"
            "    \"content\": \"(Fato extraído de forma clara, ex: 'Max odeia reuniões de manhã')\"\n"
            "  }\n"
            "]\n\n"
            "==== HISTÓRICO ====\n"
        )
        for msg in reversed(messages):
            prompt += f"{msg['role'].upper()}: {msg['content'][:300]}\n"

        # Constrói o request formatado para o LLM JSON
        sys_msg = {"role": "system", "content": "Você deve responder ESTRITAMENTE com um JSON array, sem markdown, sem caixas de código."}
        usr_msg = {"role": "user", "content": prompt}

        try:
            raw_response = str(await self._provider.complete([usr_msg], str(sys_msg)))

            # Limpa block ticks (```json ... ```) se o LLM enviar por engano
            clean_json = raw_response.strip()
            if clean_json.startswith("```json"):
                clean_json = clean_json[7:]
            if clean_json.endswith("```"):
                clean_json = clean_json[:-3]

            extracted_facts = json.loads(clean_json.strip())

            if not extracted_facts or not isinstance(extracted_facts, list):
                return "Nenhum novo fato relevante detectado."

            count = 0
            for fact in extracted_facts:
                if "category" in fact and "content" in fact:
                    await self._knowledge_repo.add_knowledge(
                        user_id=user_id,
                        category=fact["category"],
                        content=fact["content"],
                        metadata=json.dumps({"source": "extractor_routine", "conversation_id": conversation_id})
                    )
                    count += 1

            # Poda o histórico a pedido do usuário, mantendo as últimas 20 mensagens
            await self._msg_repo.keep_last_n(conversation_id, 20)

            return f"Sucesso: {count} memórias destiladas e salvas na Knowledge Base.\nO histórico antigo foi podado (apenas as 20 mensagens mais recentes foram mantidas para liberar memória de contexto)."

        except json.JSONDecodeError as exc:
            logger.error(f"[KnowledgeExtractor] Falha ao parsear JSON da IA: {raw_response} - Erro: {exc}")
            return "Erro ao extrair memórias (formato inválido da IA)."
        except Exception as e:
            logger.error(f"[KnowledgeExtractor] Erro crítico na extração: {e}")
            return f"Erro crítico na extração: {str(e)}"
