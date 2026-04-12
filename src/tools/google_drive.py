"""
src/tools/google_drive.py — DriClaw
Ferramenta para operações de CRUD no Google Drive.
Suporta listar, subir, baixar e deletar arquivos em uma pasta específica.
"""
import asyncio
import io
import logging
import os
from typing import Any, Optional

from google.auth.transport.requests import Request
from google.oauth2 import service_account
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload, MediaIoBaseDownload

import config

from .base_tool import BaseTool

logger = logging.getLogger(__name__)

class GoogleDriveTool(BaseTool):
    """Tool para integração com Google Drive via OAuth2."""

    name = "google_drive"
    # ... (descrição mantida igual)
    description = (
        "Gerencia arquivos no Google Drive. Operações (action): 'list', 'upload', 'download', 'search', 'move', 'rename', 'create_folder'.\n"
        "- 'list': Lista arquivos na pasta padrão ou 'parent_id'.\n"
        "- 'upload': Sobe arquivo local. Requer 'file_path' e 'name'. Opcional: 'parent_id'.\n"
        "- 'download': Baixa um arquivo. Requer 'file_id' (ou index).\n"
        "- 'search': Busca arquivos globalmente por nome ('query').\n"
        "- 'move': Move um arquivo para outra pasta. Requer 'file_id' e 'destination_id'.\n"
        "- 'rename': Renomeia um arquivo. Requer 'file_id' e 'new_name'.\n"
        "- 'create_folder': Cria uma pasta. Requer 'name'. Opcional: 'parent_id'.\n"
        "DICA: Se você passar apenas 'file_id' ou 'index' sem 'action', assumirei que você quer fazer o download."
    )

    def __init__(self):
        self.folder_id = config.GOOGLE_DRIVE_FOLDER_ID
        self.api_key = config.GOOGLE_DRIVE_API_KEY
        self.service = None # Inicializado sob demanda ou em execute
        from src.memory.tool_cache_repo import ToolCacheRepository
        self._cache_repo = ToolCacheRepository()

    async def _retry_with_backoff(self, func, max_retries: int = 3, base_delay: float = 1.0):
        """Retry logic com exponential backoff para falhas transitórias."""
        last_error = None
        for attempt in range(max_retries):
            try:
                return func()
            except Exception as e:
                last_error = e
                if attempt < max_retries - 1:
                    delay = base_delay * (2 ** attempt)
                    logger.warning(f"[GoogleDriveTool] Tentativa {attempt + 1} falhou: {type(e).__name__}. Aguardando {delay}s...")
                    await asyncio.sleep(delay)
                else:
                    logger.error(f"[GoogleDriveTool] Falha após {max_retries} tentativas: {last_error}")
        raise last_error

    def _get_service(self):
        """Inicializa o serviço do Google Drive usando OAuth2 como prioridade."""
        token_path = os.path.join(config.BASE_DIR, "token.json")
        creds_path = os.path.join(config.BASE_DIR, "google_drive_creds.json") # Service Account fallback
        creds = None

        # Tentar OAuth2 (Caminho n8n)
        if os.path.exists(token_path):
            try:
                creds = Credentials.from_authorized_user_file(token_path, ['https://www.googleapis.com/auth/drive'])
                if creds and creds.expired and creds.refresh_token:
                    logger.info("[GoogleDriveTool] Renovando token expirado...")
                    creds.refresh(Request())
                    with open(token_path, 'w') as token:
                        token.write(creds.to_json())
            except Exception as e:
                logger.error(f"[GoogleDriveTool] Erro ao carregar token.json: {e}")
                creds = None

        if creds:
            logger.info("[GoogleDriveTool] Autenticação via OAuth2 (Usuário) ativa.")
            return build('drive', 'v3', credentials=creds)

        # Fallback para Service Account
        try:
            if os.path.exists(creds_path):
                logger.info(f"[GoogleDriveTool] Usando Service Account de {creds_path}")
                creds = service_account.Credentials.from_service_account_file(
                    creds_path,
                    scopes=['https://www.googleapis.com/auth/drive']
                )
                return build('drive', 'v3', credentials=creds)
            else:
                logger.warning("[GoogleDriveTool] Credenciais não encontradas. Usando API Key (limitado).")
                return build('drive', 'v3', developerKey=self.api_key)
        except Exception as e:
            logger.error(f"[GoogleDriveTool] Erro ao instanciar serviço: {str(e)}")
            return None

    async def _resolve_id(self, conversation_id: str, item_id: str) -> str:
        """Traduz um índice (1, 2, 3) para o ID real do Drive se disponível."""
        cached_id = await self._cache_repo.get_value(conversation_id, self.name, item_id)
        if cached_id:
            logger.info(f"[GoogleDriveTool] ID resolvido do DB: {item_id} -> {cached_id}")
            return cached_id
        return item_id

    async def execute(self, conversation_id: str, user_id: str = "default_user", **kwargs: Any) -> Any:
        from src.memory.user_repo import UserRepository
        repo = UserRepository()
        if not await repo.is_admin(user_id):
            return "Acesso Negado: Esta ferramenta é restrita ao administrador do sistema."
        # Garante que o serviço existe antes de começar
        if not self.service:
            self.service = self._get_service()

        if not self.service:
            return "Erro: O serviço do Google Drive não pôde ser inicializado. Verifique as credenciais."

        action = kwargs.get("action")

        # Retry Wrapper para lidar com WinError 10053 ou interrupções de conexão
        try:
            return await self._execute_internal(conversation_id, user_id, **kwargs)
        except Exception as e:
            error_str = str(e)
            if "10053" in error_str or "connection" in error_str.lower() or "aborted" in error_str.lower():
                logger.warning(f"[GoogleDriveTool] Conexão abortada detectada ({error_str}). Tentando renovar serviço...")
                try:
                    self.service = self._get_service()
                    if self.service:
                        return await self._execute_internal(conversation_id, user_id, **kwargs)
                except Exception as retry_e:
                    logger.error(f"[GoogleDriveTool] Falha na segunda tentativa após renovação: {retry_e}")
                    return f"Erro de conexão com Google Drive: {str(retry_e)}"

            logger.error(f"[GoogleDriveTool] Erro na execução: {e}", exc_info=True)
            return f"Erro ao processar operação no Google Drive: {str(e)}"

    async def _execute_internal(self, conversation_id: str, user_id: str = "default_user", **kwargs: Any) -> Any:
        action = kwargs.get("action")
        file_id_raw = kwargs.get("file_id") or kwargs.get("id") or kwargs.get("index")

        # Heurística: se tem ID mas não tem action, provavelmente é download
        if not action and file_id_raw:
            action = "download"
        elif not action:
            action = "list"

        try:
            if action == "list":
                parent_id = kwargs.get("parent_id")
                # Resolve parent_id se for um índice
                resolved_parent = None
                if parent_id:
                    resolved_parent = await self._resolve_id(conversation_id, str(parent_id))
                return await self._list_files(conversation_id, resolved_parent)
            elif action == "upload":
                file_path = kwargs.get("file_path")
                name = kwargs.get("name")
                mimetype = kwargs.get("mimetype")
                parent_id = kwargs.get("parent_id")
                if not file_path:
                    return "Erro: Parâmetro 'file_path' obrigatório para upload."

                # Resolve parent_id se for um índice
                resolved_parent = None
                if parent_id:
                    resolved_parent = await self._resolve_id(conversation_id, str(parent_id))

                return await self._upload_file(file_path, name, mimetype, resolved_parent)
            elif action == "create_folder":
                name = kwargs.get("name")
                parent_id = kwargs.get("parent_id")
                if not name:
                    return "Erro: Parâmetro 'name' obrigatório para criar pasta."

                # Resolve parent_id se for um índice
                resolved_parent = None
                if parent_id:
                    resolved_parent = await self._resolve_id(conversation_id, str(parent_id))

                return await self._create_folder(name, resolved_parent)
            elif action == "download":
                if not file_id_raw:
                    return "Erro: Parâmetro 'file_id' obrigatório para download."
                resolved_id = await self._resolve_id(conversation_id, str(file_id_raw))
                return await self._download_file(resolved_id)
            elif action == "search":
                query = kwargs.get("query")
                parent_id = kwargs.get("parent_id") # Opcional: restringir a uma pasta
                if not query:
                    return "Erro: Parâmetro 'query' obrigatório para busca."
                return await self._search_files(conversation_id, query, parent_id)
            elif action == "move":
                file_id = kwargs.get("file_id") or file_id_raw
                destination_id = kwargs.get("destination_id")
                if not file_id or not destination_id:
                    return "Erro: Parâmetros 'file_id' e 'destination_id' obrigatórios para mover."
                resolved_file = await self._resolve_id(conversation_id, str(file_id))
                resolved_dest = await self._resolve_id(conversation_id, str(destination_id))
                return await self._move_file(resolved_file, resolved_dest)
            elif action == "rename":
                file_id = kwargs.get("file_id") or file_id_raw
                new_name = kwargs.get("new_name")
                if not file_id or not new_name:
                    return "Erro: Parâmetros 'file_id' e 'new_name' obrigatórios para renomear."
                resolved_file = await self._resolve_id(conversation_id, str(file_id))
                return await self._rename_file(resolved_file, new_name)
            elif action == "delete":
                return "Ação 'delete' está temporariamente desativada por motivos de segurança. Peça ao usuário para habilitar se necessário."
            else:
                return f"Erro: Ação '{action}' não reconhecida."
        except Exception as e:
            logger.error(f"[GoogleDriveTool] Erro na execução ({action}): {str(e)}")
            return f"Erro ao processar operação no Google Drive: {str(e)}"

    async def _list_files(self, conversation_id: str, parent_id: Optional[str] = None) -> str:
        """Lista arquivos em uma pasta. Se parent_id for None, usa o padrão do config."""
        p_id = parent_id or self.folder_id

        # Filtro: não lixo. Se tiver parent, restringe.
        query_parts = ["trashed = false"]
        if p_id:
            query_parts.append(f"'{p_id}' in parents")

        q = " and ".join(query_parts)

        results = await self._retry_with_backoff(
            lambda: self.service.files().list(
                q=q,
                pageSize=30,
                fields="files(id, name, mimeType)"
            ).execute()
        )

        items = results.get('files', [])
        if not items:
            return f"Nenhum arquivo encontrado no local solicitado ({p_id or 'Raiz'})."

        new_mapping = {str(i): item['id'] for i, item in enumerate(items, 1)}
        await self._cache_repo.save_mapping(conversation_id, self.name, new_mapping)

        return {
            "folder_id": p_id,
            "count": len(items),
            "files": [
                {
                    "index": str(i),
                    "id": item["id"],
                    "name": item["name"],
                    "mimeType": item["mimeType"],
                    "is_folder": item["mimeType"] == 'application/vnd.google-apps.folder'
                }
                for i, item in enumerate(items, 1)
            ]
        }

    async def _search_files(self, conversation_id: str, query: str, parent_id: Optional[str] = None) -> str:
        """Busca arquivos por nome. Se parent_id for None, a busca é GLOBAL."""
        query_parts = [f"name contains '{query}'", "trashed = false"]
        if parent_id:
            query_parts.append(f"'{parent_id}' in parents")

        q = " and ".join(query_parts)

        results = await self._retry_with_backoff(
            lambda: self.service.files().list(
                q=q, pageSize=15, fields="files(id, name, mimeType)"
            ).execute()
        )
        items = results.get('files', [])

        if not items:
            return f"Nenhum arquivo ou pasta encontrado para a busca '{query}'."

        new_mapping = {}
        output = [f"🔍 Resultados para '{query}':"]
        for i, item in enumerate(items, 1):
            idx_str = str(i)
            new_mapping[idx_str] = item['id']
            type_label = "📁" if item['mimeType'] == 'application/vnd.google-apps.folder' else "📄"
            output.append(f"{idx_str}. {type_label} {item['name']} ({item['mimeType']})")

        await self._cache_repo.save_mapping(conversation_id, self.name, new_mapping)
        new_mapping = {str(i): item['id'] for i, item in enumerate(items, 1)}
        await self._cache_repo.save_mapping(conversation_id, self.name, new_mapping)

        return {
            "query": query,
            "count": len(items),
            "files": [
                {
                    "index": str(i),
                    "id": item["id"],
                    "name": item["name"],
                    "mimeType": item["mimeType"],
                    "is_folder": item["mimeType"] == 'application/vnd.google-apps.folder'
                }
                for i, item in enumerate(items, 1)
            ]
        }

    async def _delete_file(self, file_id: str) -> str:
        """Deleta um arquivo pelo ID."""
        try:
            self.service.files().delete(fileId=file_id).execute()
            return f"Arquivo com ID {file_id} deletado com sucesso do Google Drive."
        except Exception as e:
            logger.error(f"[GoogleDriveTool] Erro ao deletar arquivo {file_id}: {e}")
            return f"Erro ao deletar arquivo: {str(e)}"

    async def _create_folder(self, name: str, parent_id: Optional[str] = None) -> str:
        """Cria uma pasta no Google Drive, verificando se já existe."""
        try:
            p_id = parent_id or self.folder_id

            # Verificação de existência
            query = f"name='{name}' and mimeType='application/vnd.google-apps.folder' and trashed=false"
            if p_id:
                query += f" and '{p_id}' in parents"

            results = self.service.files().list(q=query, fields="files(id, name)").execute()
            items = results.get('files', [])

            if items:
                folder_id = items[0]['id']
                logger.info(f"[GoogleDriveTool] Pasta '{name}' já existe. ID: {folder_id}")
                return f"AVISO: A pasta '{name}' já existe na pasta destino. ID: {folder_id}"

            file_metadata = {
                'name': name,
                'mimeType': 'application/vnd.google-apps.folder'
            }

            if p_id:
                file_metadata['parents'] = [p_id]

            file = self.service.files().create(body=file_metadata, fields='id').execute()
            folder_id = file.get('id')
            return f"Pasta '{name}' criada com sucesso! ID: {folder_id}"
        except Exception as e:
            logger.error(f"[GoogleDriveTool] Erro ao criar pasta: {e}")
            return f"Erro ao criar pasta: {str(e)}"

    async def _upload_file(self, file_path: str, name: Optional[str] = None, mimetype: Optional[str] = None, parent_id: Optional[str] = None) -> str:
        # Fallback de resiliência: se o caminho não existir, tenta procurar no TMP_DIR
        if not os.path.exists(file_path):
            filename_only = os.path.basename(file_path)
            alt_path = os.path.join(config.TMP_DIR, filename_only)
            if os.path.exists(alt_path):
                logger.info(f"[GoogleDriveTool] Path original {file_path} não encontrado. Usando fallback: {alt_path}")
                file_path = alt_path
            else:
                return f"Erro: Arquivo local não encontrado em {file_path} nem no fallback {alt_path}"
        else:
            logger.info(f"[GoogleDriveTool] Fazendo upload de: {file_path}")

        filename = name or os.path.basename(file_path)
        file_metadata = {
            'name': filename
        }

        p_id = parent_id or self.folder_id
        if p_id:
            file_metadata['parents'] = [p_id]

        mimetype = mimetype or "application/octet-stream"

        # Para arquivos pequenos, resumable=False é mais estável no Windows/Scripts simples
        media = MediaFileUpload(file_path, mimetype=mimetype, resumable=False)

        file = self.service.files().create(
            body=file_metadata,
            media_body=media,
            fields='id'
        ).execute()

        file_id = file.get('id')
        return f"Arquivo '{filename}' enviado com sucesso para o Drive! ID: {file_id}"

    async def _download_file(self, file_id: str) -> str:
        # Obter metadados primeiro para saber o nome
        file_meta = self.service.files().get(fileId=file_id).execute()
        filename = file_meta.get('name', f"file_{file_id}")

        # Garante que o diretório temporário existe
        if not os.path.exists(config.TMP_DIR):
            os.makedirs(config.TMP_DIR)

        local_path = os.path.join(config.TMP_DIR, filename)

        request = self.service.files().get_media(fileId=file_id)
        fh = io.FileIO(local_path, 'wb')
        downloader = MediaIoBaseDownload(fh, request)

        done = False
        while not done:
            status, done = downloader.next_chunk()

        # Retornamos uma tag que o AgentController sabe interpretar para enviar via WhatsApp
        return f"Arquivo '{filename}' baixado com sucesso!\n[SISTEMA_SEND_FILE:{local_path.replace(chr(92), '/')}]"

    async def _move_file(self, file_id: str, destination_id: str) -> str:
        """Move um arquivo de pasta."""
        try:
            # Recuperar os pais atuais para remover
            file = self.service.files().get(fileId=file_id, fields='parents').execute()
            parents = file.get('parents', [])
            previous_parents = ",".join(parents)

            # Mover o arquivo
            file = self.service.files().update(
                fileId=file_id,
                addParents=destination_id,
                removeParents=previous_parents,
                fields='id, parents'
            ).execute()

            return f"Arquivo {file_id} movido com sucesso para a pasta {destination_id}."
        except Exception as e:
            logger.error(f"[GoogleDriveTool] Erro ao mover arquivo {file_id}: {e}")
            return f"Erro ao mover arquivo: {str(e)}"

    async def _rename_file(self, file_id: str, new_name: str) -> str:
        """Renomeia um arquivo."""
        try:
            file_metadata = {'name': new_name}
            self.service.files().update(
                fileId=file_id,
                body=file_metadata,
                fields='id, name'
            ).execute()
            return f"Arquivo renomeado com sucesso para '{new_name}'."
        except Exception as e:
            logger.error(f"[GoogleDriveTool] Erro ao renomear arquivo {file_id}: {e}")
            return f"Erro ao renomear arquivo: {str(e)}"

