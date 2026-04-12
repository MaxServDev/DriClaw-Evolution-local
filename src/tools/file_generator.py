"""
src/tools/file_generator.py — DriClaw
Ferramenta para gerar arquivos de texto localmente.
"""
import logging
import os
from typing import Any

import config
from src.tools.base_tool import BaseTool

logger = logging.getLogger(__name__)

class FileGeneratorTool(BaseTool):
    """Tool para gerar arquivos de texto temporários."""

    name = "file_generator"
    description = (
        "Gera um arquivo físico (PDF, TXT, CSV etc) a partir do conteúdo fornecido. "
        "Você DEVE incluir obrigatoriamente a tag [SISTEMA_SEND_FILE:caminho] na sua resposta final "
        "para que o sistema processe o envio para o WhatsApp do usuário. "
        "NÃO suba no Google Drive a menos que o usuário peça explicitamente 'salva isso no meu drive'.\n"
        "Action Input: {\"filename\": \"resumo.txt\", \"content\": \"Texto aqui...\"}"
    )

    async def execute(self, conversation_id: str, user_id: str = "default_user", **kwargs: Any) -> str:
        filename = kwargs.get("filename")
        content = kwargs.get("content")

        if not filename or not content:
            return "Erro: Parâmetros 'filename' e 'content' são obrigatórios."

        # Casting explícito para satisfazer o linter e garantir tipos
        filename = str(filename)
        content = str(content)

        # Garante que o diretório temporário existe
        if not os.path.exists(config.TMP_DIR):
            os.makedirs(config.TMP_DIR)

        file_path = os.path.join(config.TMP_DIR, filename)

        try:
            # Se for PDF, usamos a biblioteca fitz (PyMuPDF) para gerar um arquivo binário válido
            if filename.lower().endswith(".pdf"):
                try:
                    import re
                    import textwrap

                    import fitz

                    doc = fitz.open()

                    # Filtro vital: A fonte nativa 'helv' do PyMuPDF falha silenciosamente
                    safe_content = re.sub(r'[^\x00-\x7F\u00C0-\u00FF\n\r\t]', '', content)

                    margin = 50
                    width, height = 595, 842
                    line_height = 14

                    page = doc.new_page(width=width, height=height)
                    y = margin

                    for raw_line in safe_content.split('\n'):
                        # Wrap lines natively (approx 90 chars fit in A4 width at size 11)
                        wrapped_lines = textwrap.wrap(raw_line, width=90) if raw_line.strip() else [""]

                        for wl in wrapped_lines:
                            if y > height - margin:
                                page = doc.new_page(width=width, height=height)
                                y = margin

                            page.insert_text(fitz.Point(margin, y), wl, fontsize=11, fontname="helv")
                            y += line_height

                    doc.save(file_path)
                    doc.close()
                    logger.info(f"[FileGenerator] PDF paginado gerado com sucesso: {file_path}")
                except ImportError:
                    logger.error("[FileGenerator] Erro: Biblioteca 'PyMuPDF' (fitz) não instalada para gerar PDF.")
                    return "Erro interno: Suporte a PDF não está configurado corretamente no servidor."
            else:
                # Para outros tipos (.txt, .md, .csv etc), mantemos a escrita de texto puro
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(content)
                logger.info(f"[FileGenerator] Arquivo de texto gerado: {file_path}")

            # Normaliza o caminho para usar barras normais (evita problemas de escape em regex/JSON)
            clean_file_path = file_path.replace("\\", "/")

            # Retorna a tag do sistema para o Controller enviar automaticamente
            return f"Arquivo '{filename}' gerado com sucesso em {clean_file_path}.\n[SISTEMA_SEND_FILE:{clean_file_path.replace(chr(92), '/')}]"
        except Exception as e:
            logger.error(f"[FileGenerator] Erro ao gerar arquivo: {e}")
            return f"Erro ao gerar arquivo: {str(e)}"
