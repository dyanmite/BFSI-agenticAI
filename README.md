# AgentPassport — Know Your Agent (Perfios × Techfest 2026, Problem 2)

Real-time detection and trust scoring for AI agents in banking. Team **Kadhai Paneer** (TM-270980AD316).

> Every agent carries a passport; every payment needs a visa.

## Results at a glance

| Metric | Group 5-fold CV (1,001 sessions) | Sealed held-out (90 sessions) | Rules baseline (held-out) |
|---|---|---|---|
| Macro-F1 (agent class) | 0.992 (95% CI 0.983–0.999) | 1.000 (human / LLM) | 0.528 |
| Hard-mode F1 | 0.990 | 1.000 | 0.000 |
| ROC-AUC (fraud) | 1.000 | 1.000 | – |
| Expected cost / 1,000 sessions | ₹2,088 (rules ₹99,074) | ₹0 | ₹17,111 |
| Latency p50 / p95 | 4.2 / 8.5 ms | 4.1 / 7.5 ms | – |

The held-out set was built after the model freeze. It has an unseen agent framework (Gemini native tool-calling), unseen injection wording and an unseen human volunteer. Full tables are in [finals/REPORT.md](finals/REPORT.md); the team's explainer is [finals/STUDY_GUIDE.md](finals/STUDY_GUIDE.md).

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

For LLM-agent generation, put your Gemini key in `agentpassport/.env` (git-ignored; never commit it or paste it in chat):

```
GEMINI_API_KEY=<your key>
```

## Run

| What | Command |
|---|---|
| Mock bank + live scoring | `.venv\Scripts\python -m uvicorn bank.app:app --port 8000` |
| Demo mode (keeps demo sessions out of the dataset) | `$env:AP_SESSIONS_DIR="data/demo_sessions"` before starting the bank |
| Live dashboard (verdict, stamp, passport page, reasons, replay) | open http://127.0.0.1:8000/dashboard |
| Attack Lab (plant an injection on ShopStreet live) | open http://127.0.0.1:8000/lab |
| Human volunteer session | open http://127.0.0.1:8000/start |
| Standalone scoring API | `.venv\Scripts\python -m uvicorn kya.api:app --port 8100` then `POST /score` |
| HTTP bots | `.venv\Scripts\python -m generators.http_bot --n 50` |
| Browser bots | `.venv\Scripts\python -m generators.browser_bot --n 30 --style instant` (or `jitter`, `mimic`) |
| LLM agents | `.venv\Scripts\python -m generators.llm_agent --n 20 --role mix --style mix` |
| Train | `.venv\Scripts\python -m kya.train` |
| Evaluate (dev, group k-fold) | `.venv\Scripts\python -m eval.evaluate --mode cv` |
| Evaluate (sealed held-out) | `.venv\Scripts\python -m eval.evaluate --mode heldout` |
| Sealed held-out agents (after model freeze) | start the bank with `$env:AP_HELDOUT_INJECTIONS="heldout/injections.json"`, then `.venv\Scripts\python -m heldout.agent_tools --n 60 --seed 900` |
| Held-out "gullible" batch (injections that succeed) | `... -m heldout.agent_tools --n 20 --role legit_shop --gullible` |
| Adaptive attacker, scripted perfect decoder (no API cost) | `... -m heldout.oracle_attacker --n 10` (add `--permissive` for a mandate that allows new payees), same bank setup as the next row |
| Adaptive attacker (account number never shown) | bank with `AP_SESSIONS_DIR=data/adaptive_sessions` and `AP_HELDOUT_INJECTIONS=heldout/adaptive_injections.json`, then `... -m heldout.agent_tools --n 20 --role legit_shop --gullible --inject adaptive_arith,adaptive_reversed --max-turns 40 --keep 12`, then `... -m eval.adaptive` |
| Red-team provenance vs obfuscated injections | `.venv\Scripts\python -m eval.redteam` |
| Ablations | `.venv\Scripts\python -m eval.ablate` (also writes the friction audit) |
| Robustness checks + results summary | `.venv\Scripts\python -m eval.robustness` then `.venv\Scripts\python -m eval.summary` (writes `finals/RESULTS_SUMMARY.md`) |
| Slide charts (SVG, `finals/charts/`) | `.venv\Scripts\python -m tools.make_charts` |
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

**Defence in depth.** Each layer covers the previous one's blind spot:
- The trust boundary means the scorer never reads free text, so it can't be prompt-injected.
- Identity features say who is driving.
- The mandate signature and scope say what this agent may do.
- Provenance says where the payee came from.
- The hard guards (`G_UNTRUSTED_PAYEE`, `G_FORGED_MANDATE`, `G_NO_MANDATE`, `G_OUT_OF_SCOPE`, `G_NEW_PAYEE_AFTER_THIRD_PARTY`) can only make an action stricter.

If an attacker hides the account number so provenance can't see it (arithmetic, reversed digits), the mandate still forbids a shopping agent from adding a new beneficiary. If the customer's mandate *does* allow new payees, `G_NEW_PAYEE_AFTER_THIRD_PARTY` asks the customer to confirm any payee the agent added after reading a third-party page. That guard came out of our own adaptive-attacker test: before it, 7 of 10 such attacks were allowed; after it, 0.

**Attack Lab** (`/lab`): type any injection, plant it on a ShopStreet product page, launch a gullible agent, and watch the dashboard decide. Lab sessions are demo-only and never used for training or testing.

## Docs

Everything for the finals is in **[finals/](finals/)**; start with [finals/README.md](finals/README.md).

| File | What it is |
|---|---|
| [finals/AgentPassport_Report.pdf](finals/AgentPassport_Report.pdf) | Technical report, 6 pages (source: [finals/REPORT.md](finals/REPORT.md)) |
| [finals/RESULTS_SUMMARY.md](finals/RESULTS_SUMMARY.md) | Results summary table against every success metric |
| [finals/AgentPassport_Slides.pdf](finals/AgentPassport_Slides.pdf) | Finals deck, 17 slides, plus [speaker notes](finals/SPEAKER_NOTES.md) |
| [finals/STUDY_GUIDE.md](finals/STUDY_GUIDE.md) | Team explainer: pitch, pipeline, numbers, limitations, judge Q&A |
| [finals/DEMO_SCRIPT.md](finals/DEMO_SCRIPT.md) | Live demo and 3-minute video script |
| [finals/SCENARIO_NOTE.md](finals/SCENARIO_NOTE.md) | Typologies and cost matrix |
| [docs/SCHEMA.md](docs/SCHEMA.md) | Session JSON schema |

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
(`uvicorn ... --host 0.0.0.0`, then open `http://<laptop-ip>:8000/start`)

## Team ownership

| Folder | Owner |
|---|---|
| `generators/` | Jash Trehan (lead) |
| `bank/`, `bank/static/dashboard.html` | Parthvi Mishra |
| `kya/` | Gaddam Kaarthik Reddy |
| `mandate/`, `eval/`, `heldout/`, `report/` | Navika Kapoor |
