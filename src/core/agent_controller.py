"""
src/core/agent_controller.py — DriClaw
Facade central: orquestra o pipeline completo
Input → Memory → Skills → AgentLoop → Output.
"""
import logging
import os

from google.api_core import exceptions

import config
from src.interface.whatsapp_input import ParsedMessage
from src.interface.whatsapp_output import WhatsAppOutputHandler
from src.memory.memory_manager import MemoryManager
from src.providers.base_provider import ILlmProvider
from src.skills.skill_executor import SkillExecutor
from src.skills.skill_loader import SkillLoader
from src.skills.skill_router import SkillRouter
from src.tools.tool_registry import ToolRegistry

logger = logging.getLogger(__name__)


class AgentController:
    """Orquestra o pipeline: Memory → Skill → AgentLoop → Output."""

    def __init__(
        self,
        provider: ILlmProvider,
        registry: ToolRegistry,
        memory: MemoryManager,
        output: WhatsAppOutputHandler,
    ) -> None:
        self._provider = provider
        self._registry = registry
        self._memory = memory
        self._output = output
        self._loader = SkillLoader()
        self._router = SkillRouter(provider)
        self._executor = SkillExecutor()

    async def handle(self, message: ParsedMessage) -> None:
        """Processa uma mensagem validada do WhatsApp e envia a resposta."""
        user_id = message.user_id
        logger.info(f"[Controller] Processando mensagem de: {user_id}")

        try:
            # 1. Contexto de memória
            conv_id, history = await self._memory.get_context(user_id)

            # 2. Persistir input do usuário
            await self._memory.save_user_message(conv_id, user_id, message.text)

            # 3. Identificar skill adequada (hot-reload a cada mensagem)
            skills = self._loader.load_all()

            from src.memory.user_repo import UserRepository
            user_repo = UserRepository()
            user_info = await user_repo.get_user(user_id)
            is_admin = user_info.get("is_admin", 0) == 1 if user_info else False

            if not is_admin:
                skills = [s for s in skills if s.get("is_public", False)]
                logger.debug(f"[Controller] Usuário convidado. Skills públicas carregadas: {[s['name'] for s in skills]}")

            # 3.1 Suporte a Slash Commands (v3.2 - Atalhos diretos)
            skill = None
            trigger_text = message.text.strip()
            if trigger_text.startswith("/"):
                parts = trigger_text.split(" ", 1)
                cmd = parts[0][1:].lower() # Remove o "/"
                logger.info(f"[Controller] Slash Command detectado: {cmd}")

                # Executa extracão de memória antes do roteamento padrão
                if cmd == "memoria_longa":
                    from src.core.knowledge_extractor import KnowledgeExtractor
                    extractor = KnowledgeExtractor(self._provider)
                    result = await extractor.distill_conversation(conv_id, user_id)

                    # Notifica o usuário do resultado
                    final_msg = f"🧠 **Processamento de Memória Longa**\n\n{result}"
                    await self._output.send(message.remote_jid, final_msg)
                    return

                if cmd in ["memoria", "reset"]:
                    logger.info(f"[Controller] Comando de reset detectado: {cmd}")
                    await self._memory.clear_history(conv_id)
                    await self._output.send(message.remote_jid, "✨ **Memória limpa!** A partir de agora, não lembrarei das mensagens anteriores desta conversa. Como posso te ajudar do zero? 🐾")
                    return
                # Procura a skill pelo nome
                for s in skills:
                    if s.get("name") == cmd:
                        skill = s
                        # Remove o comando do texto para não poluir o prompt
                        message.text = parts[1] if len(parts) > 1 else "Continuar"
                        logger.info(f"[Controller] Bypass para skill: {cmd}")
                        break

            # 3.2 Roteamento Inteligente (se não foi via comando)
            if not skill:
                routing_text = message.text
                # Se é imagem sem legenda, pré-analisar o conteúdo
                # visual para extrair palavras-chave de roteamento.
                if message.image_b64:
                    img_hint = await self._describe_image(
                        message.image_b64,
                        message.image_mimetype or "image/jpeg",
                    )
                    if img_hint:
                        routing_text = f"{img_hint} {message.text}"

                skill = await self._router.route(
                    routing_text, skills,
                    recent_history=history[-3:]
                )

            # 3.1 Injetar Contexto Temporal (Crucial para Calendar/Tasks)
            from datetime import datetime

            import pytz
            tz = pytz.timezone(config.TIMEZONE)
            now = datetime.now(tz)
            dias_semana = ["Segunda-feira", "Terça-feira", "Quarta-feira", "Quinta-feira", "Sexta-feira", "Sábado", "Domingo"]
            temporal_context = (
                f"\n[CONTEXTO TEMPORAL]\n"
                f"Data atual: {now.strftime('%d/%m/%Y')}\n"
                f"Hora atual: {now.strftime('%H:%M:%S')}\n"
                f"Dia da semana: {dias_semana[now.weekday()]}\n"
                f"Fuso horário: America/Sao_Paulo (-03:00)\n"
            )

            # 3.2 Injetar Personalidade Dinâmica
            nome_usuario = user_info.get("name", "Convidado") if user_info else "Convidado"

            if is_admin:
                temporal_context += f"\n[SISTEMA: Você está falando com o(a) {nome_usuario}, seu criador e administrador. Trate-o(a) com intimidade, sarcasmo leve e parceria absoluta!]\n"

                # Injetar instrução dinâmica sobre habilidades de terceiros (para envio pró-ativo de mensagens)
                nomes_publicos = ", ".join([s["name"] for s in skills if s.get("is_public", False)])
                temporal_context += f"\n[REGRA - MENSAGENS PARA TERCEIROS]: NUNCA ofereça ferramentas de administrador se você enviar uma mensagem para um visitante/convidado (ex: via enviar_mensagem). O sistema RBAC permite a eles APENAS as seguintes habilidades: {nomes_publicos}. Liste EXCLUSIVAMENTE essas habilidades ao se apresentar a terceiros.]\n"
            else:
                temporal_context += f"\n[SISTEMA: Você está falando com o(a) usuário(a) '{nome_usuario}'. Seja uma assistente prestativa, educada e vibrante.]\n"

            # 4. Construir Registry filtrado para proteger a Skill Base (Geral)
            safe_registry = self._registry
            if not is_admin:
                # Sempre permitimos as ferramentas vitais agnósticas de skill
                allowed_tool_names = {"vision_analysis", "file_generator"}
                for s in skills:
                    allowed_tool_names.update(s.get("allowed-tools", []))
                    allowed_tool_names.update(s.get("required_tools", []))

                logger.info(f"[Controller] Filtrando Global Registry para convidado. Tools: {allowed_tool_names}")
                safe_registry = self._registry.filter(list(allowed_tool_names))

            # 5. Configurar AgentLoop com a skill + Contexto Temporal (v3.2)
            # Passamos 'skills' para habilitar o modo descoberta se necessário
            loop = self._executor.build(
                skill=skill,
                provider=self._provider,
                global_registry=safe_registry,
                all_skills=skills
            )
            # Injetamos o contexto temporal fora das tags de skill para clareza
            loop._extra_instructions = temporal_context + loop._extra_instructions

            # 5. Executar ReAct com histórico + mensagem atual
            current_msg = {
                "role": "user",
                "content": message.text,
            }
            messages = history + [current_msg]

            media_ctx = None
            if message.image_b64:
                media_ctx = {
                    "image_b64": message.image_b64,
                    "image_mimetype": message.image_mimetype or "image/jpeg"
                }

            response, needs_reset = await loop.run(
                messages,
                conv_id,
                user_id=user_id,
                media_context=media_ctx
            )


            # 6. Verificar se foi um Reset de Memória
            if needs_reset:
                logger.info(f"[Controller] Executando reset de memória completo para {user_id}")
                await self._memory.clear_history(conv_id)
                # Opcional: Se a resposta original continha o marcador, já limpamos.
                # Se o LLM deu um Answer depois do Reset (o que é o padrão), o needs_reset já resolve.

            # 7. Persistir resposta (se não foi reset)
            else:
                await self._memory.save_assistant_message(conv_id, user_id, response)

            # 8. Enviar resposta ao usuário (com suporte a tags de mídia)
            try:
                # 8.1 Extrair tags de arquivo/imagem
                final_response = response
                import re

                # [SISTEMA_SEND_FILE:path]
                logger.info(f"[Controller] Verificando tags no final_response (tamanho: {len(final_response)})")
                file_matches = re.findall(r"\[SISTEMA_SEND_FILE:(.*?)\]", final_response)
                logger.debug(f"[Controller] File matches encontrados: {file_matches}")
                for path in file_matches:
                    # Convertê back para Windows paths se necessário
                    clean_path = path.strip().replace('/', '\\')
                    # Se vier apenas nome de arquivo, tenta resolver em TMP_DIR.
                    if not os.path.isabs(clean_path) and not os.path.exists(clean_path):
                        candidate = os.path.join(config.TMP_DIR, clean_path)
                        if os.path.exists(candidate):
                            clean_path = candidate
                    logger.info(f"[Controller] Disparando envio de arquivo: {clean_path}")
                    # Determinar mediatype baseado na extensão
                    file_ext = clean_path.lower().split('.')[-1] if '.' in clean_path else ''
                    if file_ext in ('png', 'jpg', 'jpeg', 'gif', 'webp'):
                        mediatype = "image"
                    elif file_ext in ('pdf',):
                        mediatype = "document"
                    else:
                        mediatype = "document"
                    await self._output.send_local_media(message.remote_jid, clean_path, mediatype=mediatype)
                    final_response = final_response.replace(f"[SISTEMA_SEND_FILE:{path}]", "").strip()

                # [SISTEMA_SEND_IMAGE:path]
                image_matches = re.findall(r"\[SISTEMA_SEND_IMAGE:(.*?)\]", final_response)
                for path in image_matches:
                    # Convertê back para Windows paths se necessário
                    clean_image_path = path.strip().replace('/', '\\')
                    await self._output.send_local_media(message.remote_jid, clean_image_path, mediatype="image")
                    final_response = final_response.replace(f"[SISTEMA_SEND_IMAGE:{path}]", "").strip()

                # [SISTEMA_SEND_TEXT_AS_FILE:filename|content]
                text_file_matches = re.findall(r"\[SISTEMA_SEND_TEXT_AS_FILE:(.*?)\]", final_response, re.DOTALL)
                for match in text_file_matches:
                    if "|" in match:
                        fname, fcontent = match.split("|", 1)
                        await self._output.send_file(message.remote_jid, fcontent.strip(), fname.strip())
                        final_response = final_response.replace(f"[SISTEMA_SEND_TEXT_AS_FILE:{match}]", "").strip()

                # Remove a tag de reset, se presente, para não enviar ao usuário
                final_response = final_response.replace("[SISTEMA_REQUISICAO_RESET]", "").strip()

                # Defesa em profundidade: jamais enviar blocos internos ReAct.
                internal_react_re = re.compile(
                    r"^\s*(Thought|Action|Action Input|Observation)\s*:\s*",
                    re.IGNORECASE,
                )
                if internal_react_re.search(final_response):
                    logger.warning(
                        "[Controller] Blocos internos ReAct detectados na "
                        "resposta final. Sanitizando antes do envio."
                    )
                    safe_lines = []
                    for line in final_response.splitlines():
                        if internal_react_re.match(line):
                            continue
                        safe_lines.append(line)
                    final_response = "\n".join(safe_lines).strip()

                # Supressão total: se a IA incluiu [SISTEMA_SEM_ALERTA],
                # significa que a rotina/ação não precisa notificar o
                # usuário. Descartamos TODA a resposta.
                if "[SISTEMA_SEM_ALERTA]" in final_response:
                    logger.info(
                        "[Controller] Tag SEM_ALERTA detectada. "
                        "Resposta suprimida."
                    )
                    final_response = ""

                # Envia o texto limpo (se sobrar algo)
                if final_response:
                    await self._output.send(message.remote_jid, final_response, as_audio=message.respond_as_audio)
                    logger.info(f"[Controller] Resposta enviada para {user_id} ({len(final_response)} chars)")

            except Exception as send_exc:
                logger.error(f"[Controller] Falha ao enviar resposta/mídia: {repr(send_exc)}")

        except exceptions.ResourceExhausted:
            logger.warning(f"[Controller] Cota do Gemini atingida para {user_id}. Executando auto-limpeza de memória.")

            # 1. Avisar o usuário no WhatsApp
            await self._output.send(
                message.remote_jid,
                "⚠️ Eita! Atingimos o limite de processamento da Google por este minuto. "
                "Para manter o sistema estável, removi esta última mensagem gigante do histórico. "
                "Por favor, aguarde uns 60 segundos e tente reenviar uma versão menor. ✨"
            )

            # 2. Limpar a mensagem causadora do erro do banco (Purge-and-Replace)
            try:
                await self._memory.purge_last_user_message(conv_id)
                await self._memory.add_system_notice(conv_id, f"Mensagem de {user_id} removida por excesso de cota.")
                logger.info(f"[Controller] Memória limpa para conv_id: {conv_id}")
            except Exception as purge_exc:
                logger.error(f"[Controller] Falha ao limpar memória após erro de cota: {purge_exc}")

        except Exception as exc:
            logger.error(f"[Controller] Erro inesperado ao processar mensagem: {exc}", exc_info=True)
            try:
                await self._output.send_error(message.remote_jid)
            except Exception as send_err:
                logger.warning(f"[Controller] Falha ao enviar mensagem de erro: {send_err}")

    async def _describe_image(
        self, image_b64: str, mimetype: str
    ) -> str | None:
        """Pré-análise rápida da imagem para extrair palavras-chave
        que alimentam o roteamento de skills."""
        try:
            from openai import AsyncOpenAI
            if not config.OPENAI_API_KEY:
                return None
            client = AsyncOpenAI(api_key=config.OPENAI_API_KEY)
            resp = await client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": (
                                "Descreva o conteúdo desta imagem "
                                "em no máximo 30 palavras em "
                                "português. Foque no tema principal."
                            ),
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": (
                                    f"data:{mimetype};base64,"
                                    f"{image_b64}"
                                ),
                            },
                        },
                    ],
                }],
                max_tokens=60,
            )
            desc = resp.choices[0].message.content.strip()
            logger.info(
                f"[Controller] Pré-análise da imagem: {desc}"
            )
            return desc
        except Exception as exc:
            logger.warning(
                f"[Controller] Falha na pré-análise: {exc}"
            )
            return None
