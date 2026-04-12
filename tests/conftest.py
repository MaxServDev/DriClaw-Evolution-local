"""
tests/conftest.py — DriClaw
Configura variáveis de ambiente para testes sem depender do .env real.
"""
import os
import sys
from pathlib import Path

# Garante que o root do projeto esteja no PYTHONPATH
sys.path.insert(0, str(Path(__file__).parent.parent))

# Variáveis de ambiente mockadas para testes
os.environ.setdefault("EVOLUTION_API_URL", "http://test.evo.local")
os.environ.setdefault("EVOLUTION_API_KEY", "test-api-key")
os.environ.setdefault("EVOLUTION_INSTANCE", "test-instance")
os.environ.setdefault("EVOLUTION_WEBHOOK_SECRET", "test-webhook-secret")
os.environ.setdefault("WHATSAPP_ALLOWED_NUMBERS", "5562999990000")
os.environ.setdefault("WEBHOOK_PORT", "3000")
os.environ.setdefault("LLM_PROVIDER", "gemini")
os.environ.setdefault("GEMINI_API_KEY", "test-gemini-key")
os.environ.setdefault("DB_PATH", "./tmp/test_driclaw.db")   # banco isolado para testes
os.environ.setdefault("MEMORY_WINDOW_SIZE", "5")
os.environ.setdefault("MAX_ITERATIONS", "5")
os.environ.setdefault("TMP_DIR", "./tmp")
os.environ.setdefault("SKILLS_DIR", ".agents/skills")
