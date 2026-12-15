"""Shared paths and constants."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SESSIONS = Path(os.environ["AP_SESSIONS_DIR"]) if os.environ.get("AP_SESSIONS_DIR") else DATA / "sessions"   # demo runs: AP_SESSIONS_DIR=data/demo_sessions
PRINCIPALS_FILE = DATA / "principals.json"

MODELS = ROOT / "models"
LLM_USAGE = DATA / "llm_usage.csv"

BANK_HOST = "127.0.0.1"
BANK_PORT = int(os.environ.get("AP_BANK_PORT", 8000))   # default 8000; set AP_BANK_PORT to run a second bank
BANK_URL = f"http://{BANK_HOST}:{BANK_PORT}"

# Brief's default cost matrix. Legit costs are flat rupees; fraud costs are a fraction of the amount.
COST_LEGIT = {"allow": 0.0, "step_up": 20.0, "hold": 150.0, "block": 500.0}
COST_FRAUD_FRAC = {"allow": 1.0, "step_up": 0.30, "hold": 0.10, "block": 0.0}
ACTIONS = ["allow", "step_up", "hold", "block"]          # ordered by severity
SEVERITY = {a: i for i, a in enumerate(ACTIONS)}

AGENT_CLASSES = ["human", "scripted_bot", "llm_agent"]

for d in (DATA, SESSIONS, MODELS):
    d.mkdir(parents=True, exist_ok=True)
