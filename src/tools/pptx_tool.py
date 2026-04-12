"""
src/tools/pptx_tool.py — DriClaw
Ferramenta para manipulação de arquivos PowerPoint (.pptx).
Permite ler o conteúdo de slides e criar apresentações simples.
"""
import logging
import os
import shutil

from pptx import Presentation

import config

from .base_tool import BaseTool

logger = logging.getLogger(__name__)

class PPTXTool(BaseTool):
    """Lê, extrai texto ou cria apresentações PowerPoint (.pptx)."""

    name = "pptx_tool"

    def __init__(self):
        self.description = (
            "LEITURA E CRIAÇÃO DE POWERPOINT (.pptx).\n"
            "Argumentos:\n"
            "- action: 'read', 'create' ou 'save_template'.\n"
            "- file_path: Caminho ou nome do arquivo em tmp/ para 'read' ou 'save_template'.\n"
            "- title: Título da apresentação para 'create'.\n"
            "- slides_data: Lista de dicionários [{'title': '...', 'content': '...'}] para 'create'.\n"
            "- template_name: Nome do arquivo de modelo (ex: 'vendas.pptx') para 'create' ou 'save_template'.\n"
            "- output_filename: Nome do arquivo (sem extensão) para salvar em tmp/."
        )

    async def execute(
        self,
        conversation_id: str,
        user_id: str = "default_user",
        action: str = "",
        file_path: str = "",
        title: str = "Apresentação DriClaw",
        slides_data: list[dict] = None,
        template_name: str = "",
        output_filename: str = "presentation",
        **kwargs
    ) -> str | dict:
        """Executa a ação solicitada sobre arquivos PPTX."""

        if action == "read":
            if not file_path:
                return "⚠️ Erro: file_path é obrigatório para a ação 'read'."

            # Resolve caminho (aceita relativo a tmp ou absoluto)
            path = file_path if os.path.isabs(file_path) else os.path.join(config.TMP_DIR, os.path.basename(file_path))

            if not os.path.exists(path):
                return f"⚠️ Erro: Arquivo não encontrado em {path}."

            try:
                prs = Presentation(path)
                result = []
                for i, slide in enumerate(prs.slides, 1):
                    slide_text = []
                    for shape in slide.shapes:
                        if hasattr(shape, "text") and shape.text.strip():
                            slide_text.append(shape.text.strip())

                    result.append(f"--- Slide {i} ---\n" + "\n".join(slide_text))

                content = "\n\n".join(result)
                logger.info(f"[PPTX] Leitura de {path} concluída. {len(prs.slides)} slides.")
                return {
                    "status": "success",
                    "slides_count": len(prs.slides),
                    "content": content
                }
            except Exception as e:
                logger.error(f"[PPTX] Erro ao ler {path}: {e}")
                return f"⚠️ Erro ao ler PowerPoint: {str(e)}"

        elif action == "create":
            if not slides_data:
                return "⚠️ Erro: slides_data é obrigatório para a ação 'create'."

            try:
                # Resolve template se fornecido
                template_path = None
                if template_name:
                    if not template_name.endswith(".pptx"):
                        template_name += ".pptx"

                    potential_path = os.path.join(config.BASE_DIR, ".agents", "skills", "pptx", "templates", template_name)
                    if os.path.exists(potential_path):
                        template_path = potential_path
                        logger.info(f"[PPTX] Usando template: {template_path}")

                prs = Presentation(template_path) if template_path else Presentation()

                # Slide de Título
                title_slide_layout = prs.slide_layouts[0]
                slide = prs.slides.add_slide(title_slide_layout)
                title_shape = slide.shapes.title
                subtitle_shape = slide.placeholders[1]
                title_shape.text = title
                subtitle_shape.text = "Gerado por DriClaw AI"

                # Slides de Conteúdo
                bullet_slide_layout = prs.slide_layouts[1]
                for data in slides_data:
                    s_title = data.get("title", "Sem Título")
                    s_content = data.get("content", "")

                    slide = prs.slides.add_slide(bullet_slide_layout)
                    slide.shapes.title.text = s_title

                    body_shape = slide.placeholders[1]
                    tf = body_shape.text_frame
                    tf.text = s_content

                if not output_filename.endswith(".pptx"):
                    output_filename += ".pptx"

                save_path = os.path.join(config.TMP_DIR, output_filename)
                prs.save(save_path)

                logger.info(f"[PPTX] Apresentação criada em {save_path}")

                # Retorna com a tag para o bot enviar ao usuário
                return (
                    f"✅ Apresentação '{output_filename}' criada com sucesso!\n"
                    f"[SISTEMA_SEND_FILE:{save_path.replace(chr(92), '/')}]"
                )

            except Exception as e:
                logger.error(f"[PPTX] Erro ao criar apresentação: {e}")
                return f"⚠️ Erro ao criar PowerPoint: {str(e)}"

        elif action == "save_template":
            from src.memory.user_repo import UserRepository
            repo = UserRepository()
            if not await repo.is_admin(user_id):
                return "⚠️ Erro: Salvar novos modelos (.pptx) é uma função restrita ao administrador."

            if not file_path or not template_name:
                return "⚠️ Erro: file_path e template_name são obrigatórios for 'save_template'."

            try:
                # Resolve origem (geralmente em tmp/)
                src_path = file_path if os.path.isabs(file_path) else os.path.join(config.TMP_DIR, os.path.basename(file_path))

                if not os.path.exists(src_path):
                    return f"⚠️ Erro: Arquivo de origem não encontrado em {src_path}."

                if not template_name.endswith(".pptx"):
                    template_name += ".pptx"

                dest_dir = os.path.join(config.BASE_DIR, ".agents", "skills", "pptx", "templates")
                os.makedirs(dest_dir, exist_ok=True)
                dest_path = os.path.join(dest_dir, template_name)

                shutil.copy2(src_path, dest_path)
                logger.info(f"[PPTX] Template salvo: {dest_path}")
                return f"✅ Modelo '{template_name}' salvo com sucesso na pasta de templates da skill!"

            except Exception as e:
                logger.error(f"[PPTX] Erro ao salvar template: {e}")
                return f"⚠️ Erro ao salvar template: {str(e)}"

        return f"⚠️ Ação desconhecida: {action}. Use 'read', 'create' ou 'save_template'."
