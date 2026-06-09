# ============================================================
#  JARVIS v2 — Central Configuration
#  Change things here. Don't scatter constants across files.
# ============================================================

import pathlib

# ── Identity ───────────────────────────────────────────────
USER_NAME  = "Saurav"
USER_EMAIL = "saurav13suman@gmail.com"
LOCATION   = "Bengaluru, India"

# ── LLM ───────────────────────────────────────────────────
MODEL       = "mistral"   # swap here to change model for all agents
OLLAMA_URL  = "http://localhost:11434"

# ── Database ───────────────────────────────────────────────
# Anchored to this file's directory — always writes next to the code
DB_PATH     = pathlib.Path(__file__).parent / "jarvis.db"
DATABASE_URL = f"sqlite:///{DB_PATH}"

# ── Server ─────────────────────────────────────────────────
BACKEND_HOST = "127.0.0.1"   # change to "0.0.0.0" only if you need LAN access
BACKEND_PORT = 8000
FRONTEND_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]
