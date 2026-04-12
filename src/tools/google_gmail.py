"""
src/tools/google_gmail.py — DriClaw
Ferramenta para integração com Gmail API.
Suporta listar e-mails, ler o conteúdo de um e-mail e enviar mensagens.
"""
import asyncio
import base64
import logging
import os
import re
from email.message import EmailMessage
from typing import Any, List

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

import config
from src.tools.base_tool import BaseTool

logger = logging.getLogger(__name__)

class GoogleGmailTool(BaseTool):
    """Tool para interação com Gmail via OAuth2."""

    name = "google_gmail"
    description = (
        "Gerencia e-mails no Gmail. Operações (action): 'list', 'read', 'send', 'mark_read'.\n"
        "- 'list': Retorna APENAS metadados (Assunto, Remetente, Snippet). Padrão: mostra NÃO LIDOS apenas. Use 'all:' na query para ver TODOS (inclusive lidos).\n"
        "  Exemplo: query='all:' mostra todos | query='Social' mostra não lidos da categoria Social\n"
        "- 'read': Retorna o CONTEÚDO COMPLETO (Corpo da mensagem). Use SEMPRE que precisar ler o que está escrito no e-mail.\n"
        "- 'send': Envia e-mail. Requer 'to', 'subject', 'body'.\n"
        "- 'mark_read': Marca como lido. Requer 'id' (índice ou ID real).\n"
        "AVISO: Se você só 'listar', não terá o conteúdo completo. Use 'read' para ler."
    )

    def __init__(self):
        self.service = self._get_service()
        try:
            from src.memory.tool_cache_repo import ToolCacheRepository
            self._cache_repo = ToolCacheRepository()
        except ImportError:
            self._cache_repo = None  # Fallback se não houver cache

    async def _retry_with_backoff(self, func, max_retries: int = 3, base_delay: float = 1.0):
        """Retry logic com exponential backoff para falhas transitórias."""
        last_error = None
        for attempt in range(max_retries):
            try:
                return func()
            except Exception as e:
                last_error = e
                if attempt < max_retries - 1:
                    delay = base_delay * (2 ** attempt)  # Backoff: 1s, 2s, 4s...
                    logger.warning(f"[GoogleGmailTool] Tentativa {attempt + 1} falhou: {type(e).__name__}. Aguardando {delay}s...")
                    await asyncio.sleep(delay)
                else:
                    logger.error(f"[GoogleGmailTool] Falha após {max_retries} tentativas: {last_error}")
        raise last_error

    def _get_service(self):
        """Inicializa o serviço do Gmail usando OAuth2."""
        token_path = os.path.join(config.BASE_DIR, "token.json")
        creds = None
        self._auth_required = False

        if os.path.exists(token_path):
            try:
                creds = Credentials.from_authorized_user_file(
                    token_path, config.GOOGLE_API_SCOPES
                )
                if creds and creds.expired and creds.refresh_token:
                    logger.info("[GoogleGmailTool] Renovando token...")
                    creds.refresh(Request())
                    with open(token_path, 'w') as token:
                        token.write(creds.to_json())
            except Exception as e:
                error_str = str(e).lower()
                if "invalid_grant" in error_str or "revoked" in error_str:
                    logger.warning(
                        "[GoogleGmailTool] Token revogado — "
                        "re-autenticação necessária."
                    )
                    self._auth_required = True
                else:
                    logger.error(
                        f"[GoogleGmailTool] Erro ao carregar token.json: {e}"
                    )
                creds = None

        if creds:
            self._auth_required = False
            return build('gmail', 'v1', credentials=creds)

        logger.warning("[GoogleGmailTool] Credenciais não encontradas.")
        return None

    async def _resolve_id(self, conversation_id: str, item_id: str) -> str:
        """Traduz um índice (1, 2, 3) para o ID real do Gmail se disponível."""
        if not self._cache_repo:
            return item_id
        cached_id = await self._cache_repo.get_value(conversation_id, self.name, item_id)
        if cached_id:
            logger.info(f"[GoogleGmailTool] ID resolvido do DB: {item_id} -> {cached_id}")
            return cached_id
        return item_id

    async def execute(self, conversation_id: str, user_id: str = "default_user", **kwargs: Any) -> Any:
        from src.memory.user_repo import UserRepository
        repo = UserRepository()
        if not await repo.is_admin(user_id):
            return "Acesso Negado: Esta ferramenta é restrita ao administrador do sistema."
        # Garante que o serviço esteja inicializado com o token mais recente
        if not self.service:
            self.service = self._get_service()

        if not self.service:
            auth_url = (
                f"{config.PUBLIC_BASE_URL}/auth/google"
            )
            if getattr(self, "_auth_required", False):
                return {
                    "error": (
                        f"Token Google revogado. Clique no link para "
                        f"re-autenticar: {auth_url}"
                    )
                }
            return {
                "error": (
                    f"Serviço do Gmail não inicializado. "
                    f"Re-autentique em: {auth_url}"
                )
            }

        # Extrai action e loga a chamada
        action = kwargs.get("action", "list")
        logger.info(f"[GoogleGmailTool] Execute chamado com: action={action} | args={kwargs} | conv={conversation_id}")

        try:
            if action == "list":
                query = kwargs.get("query", "")
                max_results = int(kwargs.get("max_results", 20))
                return await self._list_messages(conversation_id, query, max_results)

            elif action == "read":
                # 'id' ou 'message_id' (suporte legível por LLM)
                id_arg = kwargs.get("id") or kwargs.get("message_id")
                if not id_arg:
                    return {"error": "O parâmetro 'id' ou 'message_id' é obrigatório para ler."}

                msg_id = await self._resolve_id(conversation_id, id_arg)
                if not msg_id:
                    return "Erro: Email não encontrado. Certifique-se de listar primeiro ou use o ID real."

                # Por padrão já NÃO marca como lido (novo comportamento)
                # Para manter compatibilidade, se alguém passar auto_mark_read=true, marca
                auto_mark_read = kwargs.get("auto_mark_read", False)
                return await self._read_message(msg_id, auto_mark_read=auto_mark_read)

            elif action == "send":
                to = kwargs.get("to")
                subject = kwargs.get("subject", "(Sem assunto)")
                body = kwargs.get("body")
                if not to or not body:
                    return {"error": "Parâmetros 'to' e 'body' são obrigatórios."}
                return await self._send_message(to, subject, body)

            elif action == "mark_read":
                id_arg = kwargs.get("id") or kwargs.get("message_id")
                if not id_arg:
                    return {"error": "O parâmetro 'id' ou 'message_id' é obrigatório."}

                # Resolve IDs (pode ser lista separada por vírgula)
                ids = [i.strip() for i in str(id_arg).split(",")]
                resolved_ids = []
                for i in ids:
                    rid = await self._resolve_id(conversation_id, i)
                    if rid: resolved_ids.append(rid)

                if not resolved_ids:
                    return "Erro: Nenhum ID válido encontrado."
                return await self._mark_read(resolved_ids)

            else:
                return {"error": f"Ação '{action}' não reconhecida pelo GoogleGmailTool."}
        except Exception as e:
            logger.error(f"[GoogleGmailTool] Erro na execução ({action}): {e}", exc_info=True)
            return {"error": str(e)}

    async def _list_messages(self, conversation_id: str, query: str, max_results: int) -> dict:
        if not self.service:
            return {"error": "Serviço Gmail não disponível."}

        processed_query = query or ""

        # NOVO: Reconhecer nomes de abas em linguagem natural e converter para category
        # Evita procurar em Primary + Social (impossível) quando usuário diz "Social"
        tab_mappings = {
            r'\bsocial\b': 'category:social',
            r'\bpromoções\b': 'category:promotions',
            r'\bpromoção\b': 'category:promotions',
            r'\bfóruns\b': 'category:forums',
            r'\bfórum\b': 'category:forums',
            r'\bprincipal\b': 'category:primary',
        }

        has_explicit_category = False
        for pattern, category_filter in tab_mappings.items():
            if re.search(pattern, processed_query, re.IGNORECASE):
                logger.info(f"[GoogleGmailTool] Detectado aba: {pattern} -> {category_filter}")
                processed_query = re.sub(pattern, "", processed_query, flags=re.IGNORECASE)
                if "category:" not in processed_query:
                    processed_query += f" {category_filter}"
                has_explicit_category = True
                break

        if not has_explicit_category and "category:" not in processed_query:
            processed_query += " category:primary"

        # Se usuário disser "all:" ou "todos", mostra TODOS os emails (inclusive lidos)
        exclude_read_filter = "all:" in processed_query or "todos:" in processed_query
        if not exclude_read_filter:
            # Se não tiver 'is:unread' ou 'label:unread', forçamos is:unread
            if "is:unread" not in processed_query and "label:unread" not in processed_query:
                processed_query += " is:unread"

        # Limpa os marcadores fake (all:, todos:)
        processed_query = processed_query.replace("all:", "").replace("todos:", "")
        processed_query = processed_query.strip()
        logger.info(f"[GoogleGmailTool] Query final: '{processed_query}' (original: '{query}')")

        results = await self._retry_with_backoff(
            lambda: self.service.users().messages().list(
                userId='me', q=processed_query, maxResults=max_results
            ).execute()
        )
        messages_raw = results.get('messages', [])

        if not messages_raw:
            return {"count": 0, "messages": [], "query": query}

        new_mapping = {}
        message_list = []

        for i, m in enumerate(messages_raw, 1):
            msg_meta = await self._retry_with_backoff(
                lambda mid=m['id']: self.service.users().messages().get(
                    userId='me',
                    id=mid,
                    format='metadata',
                    metadataHeaders=['From', 'Subject', 'Date']
                ).execute()
            )

            headers = msg_meta.get('payload', {}).get('headers', [])
            subject = next((h['value'] for h in headers if h['name'] == 'Subject'), '(Sem assunto)')
            sender = next((h['value'] for h in headers if h['name'] == 'From'), '(Desconhecido)')
            date = next((h['value'] for h in headers if h['name'] == 'Date'), '')

            idx_str = str(i)
            new_mapping[idx_str] = m['id']

            # Limpeza do snippet: remove caracteres invisíveis (ZWS, etc) que confundem a IA
            raw_snippet = msg_meta.get("snippet", "")
            clean_snippet = re.sub(r'[\u200b\u200c\u200d\u200e\u200f\u034f\ufeff]', '', raw_snippet).strip()

            # Se o snippet ficar vazio, avisa que o conteúdo está disponível via 'read'
            if not clean_snippet:
                clean_snippet = "(Conteúdo completo disponível através da ação 'read')"

            message_list.append({
                "index": idx_str,
                "from": sender,
                "subject": subject,
                "date": date,
                "snippet": clean_snippet,
                "link": f"https://mail.google.com/mail/u/0/#inbox/{m['id']}"
            })

        # Persiste o mapeamento no DB para resoluções futuras (1, 2, 3...)
        if self._cache_repo:
            await self._cache_repo.save_mapping(conversation_id, self.name, new_mapping)

        return {
            "count": len(message_list),
            "messages": message_list,
            "has_more": results.get('nextPageToken') is not None,
            "query": query
        }

    async def _read_message(self, msg_id: str, auto_mark_read: bool = False) -> dict:
        if not self.service:
            return {"error": "Serviço Gmail não disponível."}
        msg = await self._retry_with_backoff(
            lambda: self.service.users().messages().get(
                userId='me', id=msg_id
            ).execute()
        )
        payload = msg.get('payload', {})
        headers = payload.get('headers', [])

        subject = next((h['value'] for h in headers if h['name'] == 'Subject'), '(Sem assunto)')
        sender = next((h['value'] for h in headers if h['name'] == 'From'), '(Desconhecido)')
        date = next((h['value'] for h in headers if h['name'] == 'Date'), '')

        # Extração de corpo Recursiva
        def get_body(parts):
            body = ""
            html_body = ""
            for part in parts:
                mime = part.get('mimeType')
                data = part.get('body', {}).get('data', '')
                if mime == 'text/plain' and data:
                    body = base64.urlsafe_b64decode(data).decode('utf-8')
                elif mime == 'text/html' and data:
                    html_body = base64.urlsafe_b64decode(data).decode('utf-8')
                elif 'parts' in part:
                    b, h = get_body(part['parts'])
                    if b: body = b
                    if h: html_body = h
            return body, html_body

        body = ""
        html = ""
        if 'parts' in payload:
            body, html = get_body(payload['parts'])
        else:
            data = payload.get('body', {}).get('data', '')
            if data:
                body = base64.urlsafe_b64decode(data).decode('utf-8')

        final_body = body or html or msg.get('snippet', '')

        # NOVO: Se pediu para marcar como lido após ler, faz aqui
        if auto_mark_read:
            try:
                await self._mark_read([msg_id])
                logger.info(f"[GoogleGmailTool] Email {msg_id} marcado como lido após leitura.")
            except Exception as e:
                logger.warning(f"[GoogleGmailTool] Não consegui marcar como lido: {e}")

        return {
            "subject": subject,
            "from": sender,
            "date": date,
            "body": final_body,
            "snippet": msg.get("snippet", ""),
            "link": f"https://mail.google.com/mail/u/0/#inbox/{msg_id}"
        }

    async def _send_message(self, to: str, subject: str, body: str) -> dict:
        if not self.service:
            return {"error": "Serviço Gmail não disponível."}
        message = EmailMessage()
        message.set_content(body)
        if to == "me":
            profile = self.service.users().getProfile(userId='me').execute()
            to = profile.get('emailAddress', 'me')
            logger.info(f"[GoogleGmailTool] 'me' resolvido para {to}")

        message['To'] = to
        message['Subject'] = subject
        message['From'] = 'me'

        encoded_message = base64.urlsafe_b64encode(message.as_bytes()).decode()
        create_message = {'raw': encoded_message}

        await self._retry_with_backoff(
            lambda: self.service.users().messages().send(
                userId='me', body=create_message
            ).execute()
        )
        return {"status": "success", "to": to, "subject": subject}

    async def _mark_read(self, ids_to_modify: List[str]) -> dict:
        if not self.service:
            return {"error": "Serviço Gmail não disponível."}

        def _execute():
            return self.service.users().messages().batchModify(
                userId='me',
                body={'ids': ids_to_modify, 'removeLabelIds': ['UNREAD']}
            ).execute()

        try:
            await self._retry_with_backoff(_execute, max_retries=3, base_delay=1.0)
            return {"status": "success", "count": len(ids_to_modify), "action": "mark_read"}
        except Exception as e:
            logger.error(f"[GoogleGmailTool] Erro ao marcar como lido após retries: {e}")
            return {"error": f"Falha ao marcar como lido: {str(e)}. Verifique sua conexão."}
