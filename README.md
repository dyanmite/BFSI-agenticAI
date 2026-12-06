# AgentPassport — Know Your Agent (Perfios × Techfest 2026, Problem 2)

Real-time detection and trust scoring for AI agents in banking. Team **Kadhai Paneer** (TM-270980AD316).

> Every agent carries a passport; every payment needs a visa.

> **Teammates collecting human sessions:** read [docs/TEAMMATE_SETUP.md](docs/TEAMMATE_SETUP.md). AI coding agents: read [AGENTS.md](AGENTS.md) first.

For each session's event log the scorer returns: agent class (human / scripted bot / LLM agent), an
Agent Trust Score (0–100, higher is safer), an action (allow / step-up / hold / block), ranked
plain-language reason codes, and scoring latency.

## Setup (Windows, PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m playwright install chromium
.venv\Scripts\python -m mandate.principals
```

For LLM-agent generation, set your Gemini key **in your own terminal** (never commit it):

```powershell
$env:GEMINI_API_KEY = "<your key>"
```

## Run

| What | Command |
|---|---|
| Mock bank + live scoring | `.venv\Scripts\python -m uvicorn bank.app:app --port 8000` |
| Live dashboard | open http://127.0.0.1:8000/dashboard |
| Human volunteer session | open http://127.0.0.1:8000/start |
| Standalone scoring API | `.venv\Scripts\python -m uvicorn kya.api:app --port 8100` then `POST /score` |
| HTTP bots | `.venv\Scripts\python -m generators.http_bot --n 50` |
| Browser bots | `.venv\Scripts\python -m generators.browser_bot --n 30 --style instant` (or `jitter`, `mimic`) |
| LLM agents | `.venv\Scripts\python -m generators.llm_agent --n 20 --role mix --style mix` |
| Train | `.venv\Scripts\python -m kya.train` |
| Evaluate (dev, group k-fold) | `.venv\Scripts\python -m eval.evaluate --mode cv` |
| Evaluate (sealed held-out) | `.venv\Scripts\python -m eval.evaluate --mode heldout` |
| Structural guarantee tests | `.venv\Scripts\python -m pytest -q` |

## How it works

```
generators ──► MockBank (pages + JS logger + render log + third-party merchant site)
                  │ session JSON (docs/SCHEMA.md)
                  ▼
        kya/boundary.py   TRUST BOUNDARY: typed numbers/enums only; free text never passes
                  ▼
        kya/features.py   ~50 features in 5 groups: identity, delegation, scope, consistency, provenance
                  ▼
        kya/scorer.py     LightGBM agent-type head + calibrated intent head (rule baseline fallback)
                  ▼
        kya/policy.py     argmin expected ₹ cost under the brief's matrix + hard guards (only ever stricter)
                  ▼
        decision: class, trust score, action, reason codes, latency  ──► dashboard (WebSocket)
```

**Server-side value provenance.** The bank records every string it rendered, including on the
third-party merchant site. When a payee is added, the server checks whether its details came from the
principal's history, were typed fresh, or match untrusted third-party content (e.g. an injected
review). Agent-redirected payments are caught by data lineage, not guesswork.

**Mandates.** AP2-inspired compact JWS signed with the principal's Ed25519 key (`mandate/mandate.py`):
principal, agent, per-payment and total limits, number of payments, allowed merchant categories and
payees, new-payee permission, expiry. All keys are synthetic test keys.

**Labels.** Every generator labels its own sessions. A legitimate agent that ends up paying a mule
account is relabelled `compromised / prompt_injected_payee` from the bank's ground truth (money actually
reached a mule account), never from scorer features.

## Data rules

- Synthetic data only, plus consented volunteer sessions. The logger records timings, lengths and event
  types; it never records key identities or typed values.
- `data/sessions/` holds one JSON per session. `label.split == "heldout"` sessions are never read by
  training code (`eval/dataset.py`).
- Paid API declared: Gemini (Google) is used **only** to drive LLM agents for data generation. Token
  usage is logged in `data/llm_usage.csv`. The scoring path uses no LLM.

## Human sessions (target ≥ 60 sessions)

The brief requires at least 50 human **sessions**, not 50 people. Each volunteer (team + friends) does
5–10 sessions at http://127.0.0.1:8000/start, each with a different random task. Use a different
volunteer code per person (V01, V02, …): evaluation splits by person, so nobody's sessions are in both
train and test. Vary devices: laptop trackpad, mouse, and a phone on the same Wi-Fi
(`uvicorn ... --host 0.0.0.0`, then open `http://<laptop-ip>:8000/start`).

## Team ownership

| Folder | Owner |
|---|---|
| `generators/` | Jash Trehan (lead) |
| `bank/`, `bank/static/dashboard.html` | Parthvi Mishra |
| `kya/` | Gaddam Kaarthik Reddy |
| `mandate/`, `eval/`, `heldout/`, `report/` | Navika Kapoor |
