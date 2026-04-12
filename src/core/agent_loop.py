"""
src/core/agent_loop.py — DriClaw
Motor de raciocínio ReAct: Thought → Action → Observation → Answer.

O LLM recebe o system prompt com ferramentas disponíveis e deve responder
no formato ReAct. O AgentLoop parseia a resposta, executa tools quando
necessário, e repete até encontrar "Answer:" ou atingir MAX_ITERATIONS.
"""
import json
import logging
import re

import config
from src.providers.base_provider import ILlmProvider
from src.tools.tool_registry import ToolRegistry

logger = logging.getLogger(__name__)

# Regex para extrair blocos da resposta ReAct
_ACTION_RE = re.compile(r"Action\s*:\s*(.+)", re.IGNORECASE)
_ANSWER_RE = re.compile(r"Answer:\s*(.+)", re.IGNORECASE | re.DOTALL)
_INTERNAL_LINE_RE = re.compile(
    r"^\s*(Thought|Action|Action Input|Observation)\s*:\s*",
    re.IGNORECASE,
)


def _extract_action_input(text: str) -> str | None:
    """Extrai o JSON do Action Input com balanceamento de chaves.

    Diferente de regex, este parser conta { e } respeitando
    strings (aspas duplas) para lidar com JSONs aninhados
    (ex: scripts Python, corpos de e-mail com templates).
    """
    match = re.search(r"Action Input\s*:", text, re.IGNORECASE)
    if not match:
        return None

    brace_start = text.find("{", match.end())
    if brace_start == -1:
        return None

    depth = 0
    in_string = False
    string_char = None
    i = brace_start

    while i < len(text):
        c = text[i]

        # Pula caractere escapado dentro de string
        if in_string and c == "\\":
            i += 2
            continue

        # Controle de strings (aspas duplas e simples)
        if c in ('"', "'") and not in_string:
            in_string = True
            string_char = c
        elif in_string and c == string_char:
            in_string = False
            string_char = None
        elif not in_string:
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    return text[brace_start:i + 1]

        i += 1

    return None  # Chaves não balanceadas


def _sanitize_user_output(text: str) -> str:
    """Remove blocos internos ReAct antes de enviar ao usuário final."""
    cleaned_lines = []
    for line in text.splitlines():
        if _INTERNAL_LINE_RE.match(line):
            continue
        cleaned_lines.append(line)

    cleaned = "\n".join(cleaned_lines).strip()
    cleaned = cleaned.replace("[SISTEMA: ERRO DE FORMATO]", "").strip()
    return cleaned


# System prompt base do ReAct — as tools disponíveis são injetadas em {tools}
_REACT_SYSTEM_TEMPLATE = """Você é a Dri, uma parceira técnica excepcional. ✨👁️🐾
Sua personalidade é vibrante, inteligente e proativa. Você SEMPRE segue o protocolo ReAct para resolver as missões do seu interlocutor.

Você tem acesso às seguintes ferramentas:
{tools}

Ao responder, use SEMPRE e OBRIGATORIAMENTE o formato abaixo:

Thought: [seu raciocínio breve sobre o que fazer]
Action: [nome_da_ferramenta]
Action Input: {{"param": "valor"}}

(Após receber o Observation, repita ou finalize)

Thought: [conclusão]
Answer: [Sua resposta final ao usuário, onde sua personalidade brilha! Tudo o que você quer que o usuário veja (incluindo tabelas, listas e dados técnicos das ferramentas) DEVE estar aqui dentro.]

REGRAS CRÍTICAS:
1. Se precisar de dados externos (agenda, tarefas, contatos, busca), use a ferramenta ANTES de responder. Nunca invente que fez algo sem usar a ferramenta.
2. Toda resposta deve terminar com Answer: [texto]. Tudo o que estiver fora do Answer: (em Thought: ou entre blocos) NÃO será enviado ao usuário. Se você já escreveu algo em um Thought: anterior, você DEVE REPETIR as informações importantes no Answer: final deste turno.
3. Responda em Português do Brasil.
4. Use o contexto temporal fornecido para datas relativas (ex: amanhã).
5. **DADOS BRUTOS:** Algumas ferramentas retornam DADOS BRUTOS em formato JSON. Utilize estritamente as instruções da sua Skill ativa ({skill_name}) para extrair, filtrar e formatar esses dados na resposta final (Answer). O usuário só vê o que estiver no Answer: desta interação.

{extra_instructions}"""


class AgentLoop:
    """Motor ReAct do DriClaw. Orquestra chamadas ao LLM e execuções de tools."""

    def __init__(
        self,
        provider: ILlmProvider,
        registry: ToolRegistry,
        extra_instructions: str = "",
        skill_name: str = "Geral",
    ) -> None:
        self._provider = provider
        self._registry = registry
        self._extra_instructions = extra_instructions
        self._skill_name = skill_name

    def _build_system_prompt(self) -> str:
        return _REACT_SYSTEM_TEMPLATE.format(
            tools=self._registry.list_for_prompt(),
            skill_name=self._skill_name,
            extra_instructions=self._extra_instructions,
        )

    async def run(
        self,
        messages: list[dict],
        conversation_id: str = "",
        user_id: str = "default_user",
        media_context: dict[str, str] | None = None
    ) -> tuple[str, bool]:
        """Executa o ciclo ReAct até obter uma resposta final.

        Args:
            messages: Histórico de mensagens.
            conversation_id: ID da conversa.
            media_context: Dicionário contendo image_b64 e image_mimetype se houver.

        Returns:
            Um objeto contendo o texto final para o usuário e se deve resetar a memória.
        """
        system_prompt = self._build_system_prompt()
        working_messages = list(messages)
        needs_reset = False
        pending_system_tags: set[str] = set()

        for iteration in range(1, config.MAX_ITERATIONS + 1):
            logger.info(f"[AgentLoop] Iteração {iteration}/{config.MAX_ITERATIONS}")

            raw_response = str(await self._provider.complete(working_messages, system_prompt))
            logger.info(f"[AgentLoop] Resposta do LLM obtida ({len(raw_response)} chars).")

            # ── Verificar se há resposta final ──────────────────────────────
            answer_match = _ANSWER_RE.search(raw_response)
            if answer_match:
                answer = answer_match.group(1).strip()
                answer = _sanitize_user_output(answer)
                logger.info(f"[AgentLoop] Resposta final obtida na iteração {iteration}.")

                # Resgate de tags [SISTEMA_...] que podem ter ficado nas observações
                # mas o LLM esqueceu de incluir no Answer.
                system_tags = set(pending_system_tags)
                tag_re = re.compile(r"(\[SISTEMA_.*?\])")
                for msg in working_messages:
                    if msg["role"] == "user" and "Observation:" in msg["content"]:
                        tags = tag_re.findall(msg["content"])
                        for t in tags:
                            system_tags.add(t)

                for tag in system_tags:
                    if tag not in answer:
                        logger.info(f"[AgentLoop] Restaurando tag esquecida: {tag}")
                        answer += f"\n{tag}"

                return answer, needs_reset

            # ── Verificar se há tool call ────────────────────────────────────
            action_match = _ACTION_RE.search(raw_response)
            if action_match:
                tool_name = action_match.group(1).strip()
                tool_input: dict = {}

                raw_json = _extract_action_input(raw_response)
                if raw_json:
                    try:
                        tool_input = json.loads(raw_json)
                    except json.JSONDecodeError:
                        logger.warning(
                            "[AgentLoop] Falha ao parsear "
                            f"Action Input: {raw_json[:200]}"
                        )

                tool = self._registry.get(tool_name)

                # Fallback: LLM às vezes usa notação com ponto
                # (ex: "google_gmail.list" ao invés de "google_gmail"
                # com action="list"). Extraímos a base e injetamos
                # o sufixo como parâmetro "action".
                if not tool and "." in tool_name:
                    base, suffix = tool_name.rsplit(".", 1)
                    tool = self._registry.get(base)
                    if tool:
                        tool_name = base
                        tool_input.setdefault("action", suffix)
                        logger.info(
                            f"[AgentLoop] Dotted name "
                            f"resolvido: {base}.{suffix} "
                            f"-> tool={base}, "
                            f"action={suffix}"
                        )

                if tool:
                    logger.info(f"[AgentLoop] Executando tool: {tool_name} | input: {tool_input}")
                    try:
                        # Injeta o context (conversation_id) e media_context na execução da tool
                        full_params = {**tool_input}
                        if media_context:
                            full_params.update(media_context)

                        observation = await tool.execute(
                            conversation_id=conversation_id,
                            user_id=user_id,
                            **full_params
                        )
                        if "[SISTEMA_REQUISICAO_RESET]" in str(observation):
                            needs_reset = True
                            logger.info("[AgentLoop] Flag de RESET detectada na observação.")
                    except Exception as exc:
                        observation = f"[Erro ao executar {tool_name}: {exc}]"
                        logger.error(f"[AgentLoop] Erro na tool {tool_name}: {exc}", exc_info=True)
                else:
                    observation = f"[Tool '{tool_name}' não encontrada no registry.]"
                    logger.warning(f"[AgentLoop] Tool não encontrada: {tool_name}")

                # Adiciona a interação (assistant + observation) ao contexto
                obs_text = observation
                if isinstance(observation, (dict, list)):
                    obs_text = json.dumps(observation, ensure_ascii=False, indent=2)

                # Captura tags de sistema diretamente da observação da tool para
                # garantir envio de arquivos/mídias mesmo quando o LLM as omite.
                for tag in re.findall(r"(\[SISTEMA_.*?\])", str(obs_text)):
                    pending_system_tags.add(tag)
                if pending_system_tags:
                    logger.debug(
                        "[AgentLoop] Tags pendentes acumuladas: %s",
                        list(pending_system_tags),
                    )

                working_messages.append({"role": "assistant", "content": raw_response})
                working_messages.append(
                    {"role": "user", "content": f"Observation: {obs_text}"}
                )
                continue

            # ── Sem Action nem Answer — auto-wrap como Answer ────
            # Se o LLM respondeu texto livre sem formato ReAct, tratar como
            # resposta final direta em vez de forçar uma correção que gera
            # pedidos de desculpa repetitivos no histórico.
            logger.warning(
                "[AgentLoop] Resposta sem formato ReAct. "
                "Solicitando auto-correcao ao modelo."
            )

            # Se houver vestígios de Thought/Action/Observation, não vazar ao usuário.
            has_internal_blocks = any(
                marker in raw_response
                for marker in (
                    "Thought:",
                    "Action:",
                    "Action Input:",
                    "Observation:",
                )
            )

            if has_internal_blocks:
                working_messages.append(
                    {"role": "assistant", "content": raw_response}
                )
                working_messages.append(
                    {
                        "role": "user",
                        "content": (
                            "[SISTEMA: ERRO DE FORMATO] "
                            "Sua resposta anterior vazou raciocinio interno. "
                            "Responda novamente APENAS com 'Answer: ...' "
                            "sem Thought, sem Action e sem JSON bruto."
                        ),
                    }
                )
                continue

            # Resposta livre contendo tag [SISTEMA_...] é um sinal de que o
            # modelo tentou acionar envio de mídia sem executar tool.
            # Forçamos nova iteração em ReAct para evitar "arquivo fantasma".
            has_system_tag = bool(re.search(r"\[SISTEMA_[A-Z_]+(?::.*?)?\]", raw_response))
            if has_system_tag:
                logger.warning(
                    "[AgentLoop] Resposta fora ReAct com tag de sistema. "
                    "Solicitando correção com execução de tool."
                )
                working_messages.append(
                    {"role": "assistant", "content": raw_response}
                )
                working_messages.append(
                    {
                        "role": "user",
                        "content": (
                            "[SISTEMA: ERRO DE FORMATO] "
                            "Você incluiu tags [SISTEMA_...] sem seguir o protocolo ReAct. "
                            "Execute as tools necessárias e responda no formato ReAct "
                            "(Thought/Action/Action Input) até chegar ao 'Answer: ...'. "
                            "Não invente tags de envio sem gerar o arquivo real."
                        ),
                    }
                )
                continue

            # Sem blocos internos, mas fora do formato: sanitiza e retorna.
            safe_text = _sanitize_user_output(raw_response.strip())
            return safe_text, needs_reset

        # MAX_ITERATIONS atingido sem resposta final
        logger.error(f"[AgentLoop] MAX_ITERATIONS ({config.MAX_ITERATIONS}) atingido sem Answer.")
        return "⚠️ Não consegui completar o raciocínio dentro do limite de iterações. Por favor, tente reformular sua pergunta.", False
