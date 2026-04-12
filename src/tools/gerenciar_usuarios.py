"""
src/tools/gerenciar_usuarios.py — DriClaw
Ferramenta para manipulação da tabela de usuários. Exclusivo para administradores.
"""
import logging
from typing import Any

from src.memory.user_repo import UserRepository
from src.tools.base_tool import BaseTool

logger = logging.getLogger(__name__)

class GerenciarUsuariosTool(BaseTool):
    name = "gerenciar_usuarios"
    description = (
        "Gerencia os acessos dos usuários da DriClaw. Ações permitidas (parâmetro 'action'):\n"
        "- 'adicionar_usuario': requer (phone_number, name), opcional (is_admin: bool, is_active: bool)\n"
        "- 'listar_usuarios': não requer parâmetros\n"
        "- 'alterar_status': requer (phone_number), opcional (is_active: bool, is_admin: bool)\n"
        "- 'vincular_lid': requer (phone_number, whatsapp_lid)\n"
    )

    async def execute(self, conversation_id: str, user_id: str = "default_user", **kwargs: Any) -> Any:
        repo = UserRepository()
        # Validação de segurança obrigatória
        if not await repo.is_admin(user_id):
            return "Acesso Negado: Esta ferramenta é restrita a administradores do sistema."

        action = kwargs.pop("action", None)
        if not action:
            return {"error": "Parâmetro 'action' é obrigatório."}

        try:
            if action == "adicionar_usuario" or action == "alterar_status":
                phone_number = kwargs.get("phone_number")
                if not phone_number:
                    return {"error": "O parâmetro 'phone_number' é obrigatório."}

                # Se for alterar status, precisamos manter o nome anterior caso não seja passado
                name = kwargs.get("name")
                if action == "alterar_status" and not name:
                    user = await repo.get_user(phone_number)
                    if user:
                        name = user.get("name")
                    else:
                        return {"error": f"Usuário {phone_number} não encontrado."}
                elif not name:
                    return {"error": "O parâmetro 'name' é obrigatório para novos usuários."}

                # Limpar fone para evitar problemas (+55 -> 55)
                phone_number = str(phone_number).replace("+", "").replace(" ", "").replace("-", "")

                is_admin = kwargs.get("is_admin", False)
                # Parsear boolean strings se vier do LLM
                if isinstance(is_admin, str):
                    is_admin = is_admin.lower() in ("true", "1", "yes", "sim")

                is_active = kwargs.get("is_active", True)
                if isinstance(is_active, str):
                    is_active = is_active.lower() not in ("false", "0", "no", "nao", "não")

                whatsapp_lid = kwargs.get("whatsapp_lid")

                sucesso = await repo.create_user(
                    phone_number=phone_number,
                    name=name,
                    is_admin=is_admin,
                    is_active=is_active,
                    whatsapp_lid=whatsapp_lid
                )
                if sucesso:
                    return {"status": "sucesso", "mensagem": f"Usuário {name} ({phone_number}) foi salvo. Admin: {is_admin}, Ativo: {is_active}"}
                else:
                    return {"status": "erro", "mensagem": "Falha ao salvar usuário no banco de dados."}

            elif action == "vincular_lid":
                phone_number = kwargs.get("phone_number")
                whatsapp_lid = kwargs.get("whatsapp_lid")
                if not phone_number or not whatsapp_lid:
                    return {"error": "Parâmetros 'phone_number' e 'whatsapp_lid' são obrigatórios para vincular LID."}

                # Limpar fone
                phone_number = str(phone_number).replace("+", "").replace(" ", "").replace("-", "")

                # Buscar usuário existente
                user = await repo.get_user(phone_number)
                if user:
                    # Atualizar LID no usuário existente
                    name = user['name']
                    is_admin_val = bool(user['is_admin'])
                    is_active_val = bool(user['is_active'])
                else:
                    # Upsert: criar o usuário com o LID já associado
                    name = kwargs.get("name", "Convidado")
                    is_admin_val = False
                    is_active_val = True
                    logger.info(f"[GerenciarUsuariosTool] Usuário {phone_number} não encontrado. Criando com LID.")

                sucesso = await repo.create_user(
                    phone_number=phone_number,
                    name=name,
                    is_admin=is_admin_val,
                    is_active=is_active_val,
                    whatsapp_lid=whatsapp_lid
                )

                if sucesso:
                    status_msg = "atualizado" if user else "criado e vinculado"
                    return {"status": "sucesso", "mensagem": f"LID {whatsapp_lid} {status_msg} com sucesso ao usuário {name} ({phone_number})."}
                else:
                    return {"status": "erro", "mensagem": "Erro ao atualizar LID no banco de dados."}

            elif action == "listar_usuarios":
                users = await repo.get_all_users()
                return {"usuarios": users}

            else:
                return {"error": f"Ação '{action}' desconhecida."}

        except Exception as e:
            logger.error(f"[GerenciarUsuariosTool] Erro na execução ({action}): {e}", exc_info=True)
            return {"error": str(e)}
