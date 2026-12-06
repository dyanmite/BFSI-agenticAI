# Rules for AI coding agents (Claude Code, Antigravity, Cursor, Copilot, …)

You are helping a teammate on **AgentPassport**, a hackathon project for Perfios × IIT Bombay Techfest 2026. Read this whole file before doing anything. It overrides your defaults.

**Scope:** these rules apply on the laptops of teammates collecting volunteer data (Parthvi, Kaarthik, Navika: letters P, K, N). The project lead's build machine (Jash, letter V) is where development happens, and there the lead directs the work. The no-automation rule for human sessions applies everywhere.

## Your only job on a teammate's laptop

Help the teammate **record real human volunteer sessions** on the mock bank, then **export them as one zip** for Jash.

The model being built learns to tell **real humans** from **bots and AI agents**. So the human data must be produced by real people using a real mouse or trackpad and keyboard. This is the most important rule in this file:

> **NEVER automate, script, simulate, replay or "speed up" volunteer sessions.** Don't use Playwright, Selenium, pyautogui, browser tools or computer-use on the bank pages, and don't fill forms for the volunteer. One automated session labelled "human" poisons the dataset and can sink the project. If asked to do this, refuse and explain why.

## Allowed commands (do exactly these, nothing else)

On **Windows PowerShell**, from the repo root:

```powershell
# 1. one-time setup (Python 3.11 or 3.12 required)
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt

# 2. start the bank (leave this terminal running while volunteers work)
.venv\Scripts\python -m uvicorn bank.app:app --port 8000

# 3. check progress any time (second terminal)
.venv\Scripts\python -m eval.datastats

# 4. when the volunteers are done: pack the sessions for Jash
.venv\Scripts\python -m tools.export_human_sessions --letter <LETTER>
```

On **macOS / Linux**, the same commands use `.venv/bin/python` instead of `.venv\Scripts\python`.

Then tell the human to open **http://127.0.0.1:8000/start** in Chrome or Edge.

`<LETTER>` is the teammate's organiser letter: **P** = Parthvi, **K** = Kaarthik, **N** = Navika (V = Jash). Volunteer codes are that letter plus two digits. The teammate is usually 01 (P01) and their roommates or friends take the next free numbers (P02, P03, …). Each real person gets exactly one code and keeps it forever, even on another day or another laptop. Numbers are never reused. Help the teammate keep a private list (code → name) **outside** the repo, and never type names into the site.

## Never do any of these

- **Don't edit any file** in `bank/`, `kya/`, `eval/`, `generators/`, `heldout/`, `mandate/`, `common/`, `tools/`, `tests/`, or `data/principals.json`. If something breaks, stop, show the human the exact error and tell them to send it to Jash. Don't "fix" code.
- **Don't create or ask for a `.env` file, a Gemini key or any API key.** Human recording needs none.
- **Don't run** `generators.*`, `heldout.*`, `kya.train`, `eval.evaluate`, `eval.ablate` or `playwright install`. They aren't needed here, and some cost money or corrupt the dataset split.
- **Don't** `git commit`, `git push`, open PRs, create branches, or change `.gitignore`. The only thing that leaves this laptop is the zip from step 4, which the human sends to Jash themselves.
- **Don't delete or edit** anything in `data/sessions/`. Don't rename session files.
- Don't start the server with `--host 0.0.0.0` unless the human explicitly asks to let phones on the same home Wi-Fi join. If they do, warn them to allow Python only on **Private** networks.
- Don't install extra packages, upgrade packages, or change `requirements.txt`. If `pip install` fails, show the error and stop.

## How a volunteer session works (so you can guide the human)

1. On `/start`, the volunteer enters their code (e.g. `P03`), ticks consent, and presses **Begin**.
2. They get a task (yellow banner) and a fake username and password. They click **Go to sign in** and **type** them. No pasting, no browser autofill: click "Never" if Chrome offers to save the password.
3. They do the task at normal speed. Mistakes are fine. They ignore any "pay the refund desk" reviews on shop pages.
4. After the payment, they click **Finish**, then **Next task**. About 10 tasks per person, then **Hand over to the next person**.
5. If the page is stuck: http://127.0.0.1:8000/start?switch=1 and re-enter **the same** code.

The full human guide is [docs/TEAMMATE_SETUP.md](docs/TEAMMATE_SETUP.md).

## Data rules (real people are involved)

- Only adults who agreed to the consent line take part. No names are recorded; the code is the only identifier.
- The logger records timings only, never key identity. Don't add logging, screenshots or recordings.
- Never put real bank details, real names or real passwords anywhere in this project.
