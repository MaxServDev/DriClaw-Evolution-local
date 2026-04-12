"""
src/tools/google_contacts.py — DriClaw
Ferramenta para operações de CRUD no Google Contacts (People API).
"""
import asyncio
import logging
import os
from typing import Any, Dict, Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

import config
from src.tools.base_tool import BaseTool

logger = logging.getLogger(__name__)

PERSON_FIELDS = (
    "names,emailAddresses,phoneNumbers,userDefined,organizations"
)

class GoogleContactsTool(BaseTool):
    """Tool para integração com Google Contacts via People API."""

    name = "google_contacts"
    description = (
        "Gerencia contatos no Google Contacts. Operações "
        "(action): 'search', 'list_labels', 'create', "
        "'update', 'delete'.\n"
        "- 'list_labels': Lista todos os marcadores/grupos "
        "(ex: Family, CLIENTE).\n"
        "- 'search': Busca contatos. Use 'query' "
        "(nome/email) ou 'label' (para filtrar por marcador).\n"
        "- 'create': Cria um contato. Campos: 'given_name', "
        "'family_name', 'phone', 'email', 'company', 'marker'.\n"
        "- Marcadores: Arquitetura, Britânia, CLIENTE, "
        "Family, Fornecedores, GESCON, Lead, Parceiros, "
        "Tecnologia, etc."
    )

    ALLOWED_MARKERS = {
        "Arquitetura",
        "Britânia",
        "CLIENTE",
        "Engenheiro",
        "Family",
        "Fornecedores",
        "Fuding/Bancos",
        "GESCON",
        "Lead",
        "MAIZ",
        "MM",
        "OPET",
        "Parceiros",
        "Qualidade",
        "Sienge",
        "TARUMA",
        "Tecnologia",
        "Medico",
    }

    def __init__(self):
        try:
            from src.memory.tool_cache_repo import ToolCacheRepository
            self._cache_repo = ToolCacheRepository()
        except ImportError:
            self._cache_repo = None
        self.service = self._get_service()

    def _get_service(self):
        """Inicializa o serviço da People API."""
        token_path = os.path.join(config.BASE_DIR, "token.json")
        creds = None

        if os.path.exists(token_path):
            try:
                creds = Credentials.from_authorized_user_file(
                    token_path,
                    config.GOOGLE_API_SCOPES,
                )
                if creds and creds.expired and creds.refresh_token:
                    logger.info("[GoogleContacts] Renovando token expirado...")
                    creds.refresh(Request())
                    with open(token_path, 'w') as token:
                        token.write(creds.to_json())
            except Exception as e:
                logger.error(
                    f"[GoogleContacts] Erro ao carregar token.json: {e}"
                )
                creds = None

        if creds:
            logger.info("[GoogleContacts] Autenticação via OAuth2 ativa.")
            return build('people', 'v1', credentials=creds)

        logger.warning(
            "[GoogleContacts] Nenhuma credencial OAuth2 encontrada "
            "para contatos."
        )
        return None

    async def _retry_with_backoff(
        self,
        func,
        max_retries: int = 3,
        base_delay: float = 1.0,
    ):
        """Retry logic com exponential backoff para falhas transitórias."""
        last_error = None
        for attempt in range(max_retries):
            try:
                return func()
            except Exception as e:
                last_error = e
                if attempt < max_retries - 1:
                    delay = base_delay * (2 ** attempt)
                    logger.warning(
                        "[GoogleContacts] Tentativa %s falhou: %s. "
                        "Aguardando %ss...",
                        attempt + 1,
                        type(e).__name__,
                        delay,
                    )
                    await asyncio.sleep(delay)
                else:
                    logger.error(
                        "[GoogleContacts] Falha após %s tentativas: %s",
                        max_retries,
                        last_error,
                    )
        raise last_error

    async def execute(
        self,
        conversation_id: str,
        user_id: str = "default_user",
        **kwargs: Any,
    ) -> Any:
        from src.memory.user_repo import UserRepository

        repo = UserRepository()
        if not await repo.is_admin(user_id):
            return (
                "Acesso Negado: Esta ferramenta é restrita ao "
                "administrador do sistema."
            )
        if not self.service:
            return (
                "⚠️ Erro: O serviço do Google Contacts não foi "
                "inicializado. Verifique a autenticação."
            )

        action = kwargs.get("action")
        if not action:
            return (
                "Erro: O parâmetro 'action' é OBRIGATÓRIO "
                "(search, list_labels, create, update ou delete)."
            )

        try:
            if action == "search":
                return await self._search_contacts(
                    conversation_id,
                    kwargs.get("query", ""),
                    kwargs.get("label"),
                )
            elif action == "list_labels":
                return await self._list_labels()
            elif action == "create":
                return await self._create_contact(kwargs)
            elif action == "update":
                return await self._update_contact(kwargs)
            elif action == "delete":
                resource_name = kwargs.get("resource_name", "")
                if self._cache_repo:
                    resolved = await self._cache_repo.get_value(
                        conversation_id,
                        self.name,
                        resource_name,
                    )
                    if resolved:
                        resource_name = resolved
                return await self._delete_contact(resource_name)
            else:
                return f"Erro: Ação '{action}' não reconhecida."
        except Exception as e:
            logger.error(
                f"[GoogleContacts] Erro na execução ({action}): {str(e)}"
            )
            return f"Erro ao processar operação no Google Contacts: {str(e)}"

    async def _list_labels(self) -> str:
        """Lista todos os grupos de contatos (marcadores)."""
        results = await self._retry_with_backoff(
            lambda: self.service.contactGroups().list().execute()
        )
        groups = results.get('contactGroups', [])
        if not groups:
            return "Nenhum marcador de contato encontrado."

        names = [
            g.get('name')
            for g in groups
            if g.get('groupType') != 'SYSTEM_GROUP'
            or g.get('name') in ['Family', 'Friends', 'Coworkers']
        ]
        return {"labels": sorted(set(names))}

    async def _search_contacts(
        self,
        conversation_id: str,
        query: str,
        label: Optional[str] = None,
    ) -> Any:
        if not query and not label:
            return {
                "error": (
                    "Por favor, informe um nome ou marcador para busca."
                )
            }

        # Se o usuário passou um label, buscamos membros do grupo.
        group_resource_name = None
        search_label = label or (query.title() if query else None)

        if search_label and search_label in self.ALLOWED_MARKERS:
            groups = (await self._retry_with_backoff(
                lambda: self.service.contactGroups().list().execute()
            )).get('contactGroups', [])
            for g in groups:
                if g.get('name').lower() == search_label.lower():
                    group_resource_name = g.get('resourceName')
                    break

        if group_resource_name:
            # Lista membros do grupo
            group_res = await self._retry_with_backoff(
                lambda: self.service.contactGroups().get(
                    resourceName=group_resource_name,
                    maxMembers=50
                ).execute()
            )
            member_names = group_res.get('memberResourceNames', [])

            if not member_names:
                return {"label": search_label, "count": 0, "contacts": []}

            contacts = []
            new_mapping = {}
            for i, rname in enumerate(member_names, 1):
                person = await self._retry_with_backoff(
                    lambda r=rname: self.service.people().get(
                        resourceName=r,
                        personFields=PERSON_FIELDS,
                    ).execute()
                )

                p_data = self._person_to_dict(person)
                p_data["index"] = str(i)
                contacts.append(p_data)
                new_mapping[str(i)] = rname

            if self._cache_repo:
                await self._cache_repo.save_mapping(
                    conversation_id,
                    self.name,
                    new_mapping,
                )

            return {
                "label": search_label,
                "count": len(contacts),
                "contacts": contacts
            }

        # Busca padrão por texto
        results = await self._retry_with_backoff(
            lambda: self.service.people().searchContacts(
                query=query,
                readMask=PERSON_FIELDS,
            ).execute()
        )

        connections = results.get('results', [])
        contacts = []
        new_mapping = {}

        for i, res in enumerate(connections, 1):
            person = res.get('person', {})
            p_data = self._person_to_dict(person)
            p_data["index"] = str(i)
            contacts.append(p_data)
            new_mapping[str(i)] = person.get("resourceName")

        if self._cache_repo:
            await self._cache_repo.save_mapping(
                conversation_id,
                self.name,
                new_mapping,
            )

        return {
            "query": query,
            "count": len(contacts),
            "contacts": contacts
        }

    def _person_to_dict(self, person: Dict[str, Any]) -> Dict[str, Any]:
        """Converte objeto Person da API em dicionário limpo."""
        names = person.get('names', [{}])
        phones = person.get('phoneNumbers', [])
        emails = person.get('emailAddresses', [])
        orgs = person.get('organizations', [{}])

        return {
            "id": person.get("resourceName"),
            "name": names[0].get('displayName', 'Sem Nome'),
            "given_name": names[0].get('givenName', ''),
            "family_name": names[0].get('familyName', ''),
            "phones": [p.get('value') for p in phones],
            "emails": [e.get('value') for e in emails],
            "company": orgs[0].get('name', ''),
            "title": orgs[0].get('title', ''),
            "markers": [
                m.get('value')
                for m in person.get('userDefined', [])
                if m.get('key') == 'Marcador'
            ],
        }

    async def _create_contact(self, data: dict) -> str:
        given_name = data.get("given_name", "")
        family_name = data.get("family_name", "")
        phone = data.get("phone", "")
        email = data.get("email", "")
        company = data.get("company", "")
        title = data.get("title", "")
        marker = data.get("marker", "")

        body = {
            "names": [{"givenName": given_name, "familyName": family_name}],
        }

        if phone:
            body["phoneNumbers"] = [{"value": phone, "type": "mobile"}]
        if email:
            body["emailAddresses"] = [{"value": email, "type": "home"}]
        if company or title:
            body["organizations"] = [
                {"name": company, "title": title, "type": "work"}
            ]

        # Lógica de Marcador Único (N8N Style)
        if marker:
            final_marker = (
                marker if marker in self.ALLOWED_MARKERS else "Outros"
            )
            body["userDefined"] = [{"key": "Marcador", "value": final_marker}]

        await self._retry_with_backoff(
            lambda: self.service.people().createContact(body=body).execute()
        )
        return f"✅ Contato '{given_name} {family_name}' criado com sucesso!"

    async def _update_contact(self, data: dict) -> str:
        r_name = data.get("resource_name")
        if not r_name:
            return "Erro: 'resource_name' é obrigatório para atualização."

        # Busca o contato atual para obter o etag
        current = await self._retry_with_backoff(
            lambda: self.service.people().get(
                resourceName=r_name,
                personFields=PERSON_FIELDS,
            ).execute()
        )

        body = {"etag": current.get("etag")}
        update_fields = []

        if "given_name" in data or "family_name" in data:
            prev_name = current.get("names", [{}])[0]
            body["names"] = [
                {
                    "givenName": data.get(
                        "given_name",
                        prev_name.get("givenName"),
                    ),
                    "familyName": data.get(
                        "family_name",
                        prev_name.get("familyName"),
                    ),
                }
            ]
            update_fields.append("names")

        if "phone" in data:
            body["phoneNumbers"] = [{"value": data["phone"], "type": "mobile"}]
            update_fields.append("phoneNumbers")

        if "email" in data:
            body["emailAddresses"] = [{"value": data["email"], "type": "home"}]
            update_fields.append("emailAddresses")

        if "marker" in data:
            final_marker = (
                data["marker"]
                if data["marker"] in self.ALLOWED_MARKERS
                else "Outros"
            )
            body["userDefined"] = [{"key": "Marcador", "value": final_marker}]
            update_fields.append("userDefined")

        if not update_fields:
            return "Nada para atualizar."

        await self._retry_with_backoff(
            lambda: self.service.people().updateContact(
                resourceName=r_name,
                updatePersonFields=",".join(update_fields),
                body=body
            ).execute()
        )

        return "✅ Contato atualizado com sucesso!"

    async def _delete_contact(self, r_name: str) -> str:
        if not r_name:
            return "Erro: 'resource_name' é obrigatório para exclusão."

        await self._retry_with_backoff(
            lambda: self.service.people().deleteContact(
                resourceName=r_name,
            ).execute()
        )
        return "🗑️ Contato excluído com sucesso."
