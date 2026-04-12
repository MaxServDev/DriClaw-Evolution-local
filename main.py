import logging
import json
import hmac
import hashlib
from contextlib import asynccontextmanager
from fastapi import FastAPI, Header, Request, Response, HTTPException
import config
from config import validate_config
from src.interface.evolution_client import EvolutionApiClient
from src.interface.whatsapp_input import WhatsAppInputHandler
from src.interface.whatsapp_output import WhatsAppOutputHandler
from src.memory.db import close_connection
from src.memory.memory_manager import MemoryManager
from src.providers.provider_factory import ProviderFactory
from src.tools.tool_registry import ToolRegistry
from src.core.agent_controller import AgentController
from src.tools.web_search import WebSearchTool
from src.tools.reset_memory import ResetMemoryTool
from src.tools.web_reader import WebReaderTool
from src.tools.news_search import NewsSearchTool
from src.tools.google_contacts import GoogleContactsTool
from src.tools.google_calendar import GoogleCalendarTool
from src.tools.google_gmail import GoogleGmailTool
from src.tools.google_drive import GoogleDriveTool
from src.tools.script_executor import ScriptExecutorTool
from src.tools.openai_vision import VisionAssistantTool
from src.tools.activate_skill import ActivateSkillTool
from src.core.scheduler import DynamicScheduler
from src.tools.manage_routines import ManageRoutinesTool
from src.tools.file_generator import FileGeneratorTool
from src.tools.generate_image import GenerateImageTool
from src.tools.pptx_tool import PPTXTool
from src.tools.controle_financeiro.tool_wrapper import ControleFinanceiroTool
from src.tools.carteira_investimentos.tool_wrapper import CarteiraInvestimentosTool
from src.tools.gerenciar_usuarios import GerenciarUsuariosTool
from src.tools.enviar_mensagem import EnviarMensagemTool
from src.tools.manage_memory import ManageMemoryTool
from src.tools.tasks.tool_wrapper import LocalTasksTool
from src.tools.cnpj_lookup import CnpjLookupTool
from src.tools.fipe_lookup import FipeLookupTool
from src.tools.browser_subagent import BrowserSubagentTool
from src.tools.weather_lookup import WeatherLookupTool
from src.core.debouncer import MessageDebouncer


# Logging setup
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    filename="main.log",
    filemode="a",
    encoding="utf-8"
)
logger = logging.getLogger(__name__)

# Config validation
validate_config()

# Global instances
evo_client = EvolutionApiClient()
provider = ProviderFactory.create()
registry = ToolRegistry()
registry.register(WebSearchTool())
registry.register(ResetMemoryTool())
registry.register(WebReaderTool())
registry.register(NewsSearchTool())
registry.register(GoogleContactsTool())
registry.register(GoogleCalendarTool())
# registry.register(GoogleTasksTool())
registry.register(LocalTasksTool())

registry.register(GoogleGmailTool())
registry.register(GoogleDriveTool())
registry.register(ScriptExecutorTool())
registry.register(VisionAssistantTool())
registry.register(ManageRoutinesTool())
registry.register(FileGeneratorTool())
registry.register(GenerateImageTool())
registry.register(PPTXTool())
registry.register(ControleFinanceiroTool())
registry.register(CarteiraInvestimentosTool())
registry.register(GerenciarUsuariosTool())
registry.register(EnviarMensagemTool(client=evo_client))
registry.register(ManageMemoryTool())
registry.register(CnpjLookupTool())
registry.register(FipeLookupTool())
registry.register(BrowserSubagentTool())
registry.register(WeatherLookupTool())

memory = MemoryManager()
output_handler = WhatsAppOutputHandler(client=evo_client)
input_handler = WhatsAppInputHandler(client=evo_client)
controller = AgentController(
    provider=provider,
    registry=registry,
    memory=memory,
    output=output_handler,
)

registry.register(ActivateSkillTool(loader=controller._loader))
debouncer = MessageDebouncer(callback=controller.handle)
dynamic_scheduler = DynamicScheduler(controller=controller)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"[DriClaw] Started on port {config.WEBHOOK_PORT}")
    dynamic_scheduler.start()
    yield
    await dynamic_scheduler.shutdown()
    await close_connection()
    await evo_client.close()
    logger.info("[DriClaw] Shutdown complete.")


app = FastAPI(title="DriClaw Agent", lifespan=lifespan)


@app.get("/")
async def root():
    return {
        "status": "ok",
        "agent": "DriClaw",
        "health": "/health",
        "webhook": "/webhook/whatsapp",
    }


@app.get("/favicon.ico")
async def favicon():
    return Response(status_code=204)


@app.post("/webhook/whatsapp")
async def webhook_whatsapp(
    request: Request,
    apikey: str | None = Header(default=None),
    x_evolution_signature: str | None = Header(default=None),
):
    """Webhook da EvolutionAPI com validação de API Key e HMAC."""
    # 1. Validar API Key
    if apikey and apikey != config.EVOLUTION_WEBHOOK_SECRET:
        logger.warning(
            f"[Webhook] Tentativa com API Key inválida: {apikey[:10]}..."
        )
        raise HTTPException(
            status_code=401,
            detail="Unauthorized: Invalid API Key",
        )

    # 2. Ler body como bytes (para HMAC)
    body_bytes = await request.body()

    # 3. Validar HMAC do payload (se assinatura for fornecida)
    if x_evolution_signature:
        expected_sig = hmac.new(
            config.EVOLUTION_WEBHOOK_SECRET.encode(),
            body_bytes,
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(x_evolution_signature, expected_sig):
            logger.warning("[Webhook] Assinatura HMAC inválida")
            raise HTTPException(
                status_code=401,
                detail="Unauthorized: Invalid Signature",
            )
        logger.debug("[Webhook] Assinatura HMAC validada ✓")

    # 4. Parse JSON com validação
    try:
        payload = json.loads(body_bytes)
    except json.JSONDecodeError as e:
        logger.error(f"[Webhook] JSON inválido: {e}")
        raise HTTPException(status_code=400, detail="Invalid JSON in body")

    # 5. Validação básica de schema
    if "event" not in payload and "data" not in payload:
        logger.warning("[Webhook] Payload sem 'event' ou 'data'")
        raise HTTPException(
            status_code=400,
            detail="Missing 'event' or 'data' field",
        )

    # 6. Processar mensagem
    parsed = await input_handler.process(apikey, payload)
    if parsed:
        import asyncio

        asyncio.create_task(debouncer.add_message(parsed))
        logger.info(f"[Webhook] Mensagem processada: {parsed.user_id}")

    return Response(
        content='{"status":"ok"}',
        status_code=200,
        media_type="application/json",
    )


@app.get("/health")
async def health():
    return {"status": "ok", "agent": "DriClaw"}


if __name__ == "__main__":
    import uvicorn
    logger.info(f"Starting server on port {config.WEBHOOK_PORT}...")
    uvicorn.run(app, host="0.0.0.0", port=int(config.WEBHOOK_PORT))
