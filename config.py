"""
config.py â€” DriClaw
Carrega variÃ¡veis de ambiente e valida as obrigatÃ³rias antes do startup.
"""
import os
import json
import logging
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

# DiretÃ³rio raiz do projeto
BASE_DIR: str = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------------------
# VariÃ¡veis obrigatÃ³rias â€” ausÃªncia provoca falha imediata no startup
# ---------------------------------------------------------------------------
REQUIRED_VARS = [
    "EVOLUTION_API_URL",
    "EVOLUTION_API_KEY",
    "EVOLUTION_INSTANCE",
    "EVOLUTION_WEBHOOK_SECRET",
    "WHATSAPP_ALLOWED_NUMBERS",
    "WEBHOOK_PORT",
    "LLM_PROVIDER",
    "TAVILY_API_KEY",
    "NEWSDATA_API_KEY"
]


def validate_config() -> None:
    """Verifica se todas as variÃ¡veis obrigatÃ³rias estÃ£o definidas no .env.
    Deve ser a PRIMEIRA chamada em main.py.
    """
    missing = [v for v in REQUIRED_VARS if not os.environ.get(v)]
    if missing:
        raise EnvironmentError(
            f"[DriClaw] VariÃ¡veis obrigatÃ³rias ausentes no .env: {', '.join(missing)}"
        )
    logger.info("[DriClaw] ConfiguraÃ§Ã£o validada com sucesso.")


# ---------------------------------------------------------------------------
# EvolutionAPI
# ---------------------------------------------------------------------------
EVOLUTION_API_URL: str = os.environ.get("EVOLUTION_API_URL", "")
EVOLUTION_API_KEY: str = os.environ.get("EVOLUTION_API_KEY", "")
EVOLUTION_INSTANCE: str = os.environ.get("EVOLUTION_INSTANCE", "")
EVOLUTION_WEBHOOK_SECRET: str = os.environ.get("EVOLUTION_WEBHOOK_SECRET", "")
EVOLUTION_HTTP_TIMEOUT: float = float(
    os.environ.get("EVOLUTION_HTTP_TIMEOUT", "30")
)
EVOLUTION_HTTP_MAX_RETRIES: int = int(
    os.environ.get("EVOLUTION_HTTP_MAX_RETRIES", "3")
)

# Lista de nÃºmeros autorizados (E.164 sem o @s.whatsapp.net)
WHATSAPP_ALLOWED_NUMBERS: list[str] = [
    n.strip()
    for n in os.environ.get("WHATSAPP_ALLOWED_NUMBERS", "").split(",")
    if n.strip()
]

# Workaround para contornar LIDs da EvolutionAPI: mapeia um LID Ãºnico para um JID real (ex: {"LID": "5511..."})
try:
    WHATSAPP_LID_MAPPING: dict[str, str] = json.loads(os.environ.get("WHATSAPP_LID_MAPPING", "{}"))
except Exception as e:
    logger.warning(f"[Config] Falha ao carregar WHATSAPP_LID_MAPPING (JSON invÃ¡lido): {e}")
    WHATSAPP_LID_MAPPING = {}

# ---------------------------------------------------------------------------
# Servidor
# ---------------------------------------------------------------------------
WEBHOOK_PORT: int = int(os.environ.get("WEBHOOK_PORT", "3000"))
WHATSAPP_DEBOUNCE_SECONDS: int = int(os.environ.get("WHATSAPP_DEBOUNCE_SECONDS", "0"))

# ---------------------------------------------------------------------------
# IA / LLMs
# ---------------------------------------------------------------------------
LLM_PROVIDER: str = os.environ.get("LLM_PROVIDER", "gemini")
GEMINI_API_KEY: str = os.environ.get("GEMINI_API_KEY", "")

# OPENAI (STT / TTS e LLM)
OPENAI_API_KEY: str = os.environ.get("OPENAI_API_KEY", "")
OPENAI_MODEL: str = os.environ.get("OPENAI_MODEL", "gpt-4o")

DEEPSEEK_API_KEY: str = os.environ.get("DEEPSEEK_API_KEY", "")
TAVILY_API_KEY: str = os.environ.get("TAVILY_API_KEY", "").strip()
NEWSDATA_API_KEY: str = os.environ.get("NEWSDATA_API_KEY", "")

# ---------------------------------------------------------------------------
# MemÃ³ria
# ---------------------------------------------------------------------------
DB_PATH: str = os.path.join(BASE_DIR, os.environ.get("DB_PATH", "data/driclaw.db"))
MEMORY_WINDOW_SIZE: int = int(os.environ.get("MEMORY_WINDOW_SIZE", "20"))

# ---------------------------------------------------------------------------
# Agent Loop
# ---------------------------------------------------------------------------
MAX_ITERATIONS: int = int(os.environ.get("MAX_ITERATIONS", "5"))

# ---------------------------------------------------------------------------
# Google Services
# ---------------------------------------------------------------------------
GOOGLE_DRIVE_API_KEY: str = os.environ.get("GOOGLE_DRIVE_API_KEY", "")
GOOGLE_DRIVE_FOLDER_ID: str = os.environ.get("GOOGLE_DRIVE_FOLDER_ID", "")

# URL pÃºblica do servidor (usada para gerar o link de re-autenticaÃ§Ã£o OAuth2).
# Em produÃ§Ã£o com Cloudflare Tunnel, defina PUBLIC_BASE_URL no .env.
# Exemplo: PUBLIC_BASE_URL=https://dri.seudominio.com
PUBLIC_BASE_URL: str = os.environ.get(
    "PUBLIC_BASE_URL",
    f"http://localhost:{WEBHOOK_PORT}",
)

# URL de callback OAuth2 (deve estar registrada no Google Cloud Console)
GOOGLE_AUTH_CALLBACK_URL: str = os.environ.get(
    "GOOGLE_AUTH_CALLBACK_URL",
    f"{PUBLIC_BASE_URL}/auth/google/callback",
)

# Unified Scopes for Google OAuth2
GOOGLE_API_SCOPES = [
    'https://www.googleapis.com/auth/gmail.modify',
    'https://www.googleapis.com/auth/gmail.send',
    'https://www.googleapis.com/auth/calendar',
    'https://www.googleapis.com/auth/tasks',
    'https://www.googleapis.com/auth/contacts',
    'https://www.googleapis.com/auth/contacts.other.readonly',
    'https://www.googleapis.com/auth/drive'
]

# ---------------------------------------------------------------------------
# Filesystem
# ---------------------------------------------------------------------------
TMP_DIR: str = os.path.join(BASE_DIR, os.environ.get("TMP_DIR", "tmp"))
SKILLS_DIR: str = os.path.join(BASE_DIR, os.environ.get("SKILLS_DIR", ".agents/skills"))

# ---------------------------------------------------------------------------
# Timezone & LocalizaÃ§Ã£o
# ---------------------------------------------------------------------------
TIMEZONE: str = os.environ.get("TIMEZONE", "America/Sao_Paulo")

# ---------------------------------------------------------------------------
# Rotinas Proativas
# ---------------------------------------------------------------------------
ROUTINES_POLLING_INTERVAL: int = int(os.environ.get("ROUTINES_POLLING_INTERVAL", 10))