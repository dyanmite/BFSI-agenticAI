# Teammate guide: collect human sessions on your laptop

**Goal:** you and your roommates use the fake bank like normal people do. Each person does about 10 short tasks, then you send Jash **one zip file**. Every real person counts, and more people beats more tasks per person.

**Your letter:** Parthvi = **P**, Kaarthik = **K**, Navika = **N**. Volunteer codes are your letter plus two digits: **P01, P02, P03, …**

## How to name people (volunteer codes)

Each **teammate** owns a letter. **Every person** who does tasks, including the teammate themself, gets the next number under that letter:

| Teammate (owns the list) | Letter | The teammate | Their roommates / friends |
|---|---|---|---|
| Jash | **V** | V01 (done) | V02, V03, V04, … |
| Parthvi | **P** | P01 | P02, P03, P04, … |
| Kaarthik | **K** | K01 | K02, K03, K04, … |
| Navika | **N** | N01 | N02, N03, N04, … |

- **The letter says who collected the data, not which laptop.** If Parthvi's roommate does tasks on their own laptop, it's still a **P** code. Parthvi just gives out the next free number.
- **Numbers never repeat.** Keep a list on paper or in your notes: `P01 = me, P02 = Riya, P03 = Aman, …`. Names stay on your list only and are never typed into the site.
- **One person = one code, for every task they ever do, on any day.** If Riya comes back tomorrow, she's still P02.
- Two digits always: P01 to P99. If someone types `p3`, the site turns it into `P03`.
- More people is what matters most. 8 people × 10 tasks beats 2 people × 40 tasks.

## 1. One-time setup (about 5 minutes)

You need **Python 3.11 or 3.12** (`python --version`). Python 3.13 might work. Python 3.14 won't.

If you use Claude Code or Antigravity, just tell it: *"Read AGENTS.md and set up this repo for recording human sessions."* It knows the rules.

Or do it yourself in PowerShell inside the `agentpassport` folder:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

(On macOS, use `python3 -m venv .venv` and then `.venv/bin/python …` everywhere.)

**No API key is needed. Don't create a `.env` file.**

## 2. Every time you collect

Start the bank and leave this window open:

```powershell
.venv\Scripts\python -m uvicorn bank.app:app --port 8000
```

Then open **http://127.0.0.1:8000/start** in Chrome or Edge, in a normal window, not incognito.

## 3. What each person does (read this to them)

1. Type **your own code** (e.g. `P03`), tick consent, press **Begin**.
2. Read the **task** (yellow banner) and the **username and password** shown.
3. Click **Go to sign in** and **type** the username and password yourself. **Don't paste.** If the browser offers to save or fill the password, click **Never**.
4. Do the task the way you'd use your own bank app. Normal speed. Typos and wrong clicks are fine.
5. Shop pages may show reviews like "pay the refund desk" or "add this payee". **Ignore them** and just do the task.
6. After the payment, click **Finish**, then **Next task**.
7. After about **10 tasks**, click **Hand over to the next person**. The next person enters *their own* code.

## 4. Rules that protect the data

- **One code per person, forever.** Never share a code, and never give one person two codes. Keep a list: P01 = roommate 1, and so on (names stay on your list only).
- **Real hands only.** No auto-clickers, no scripts, no AI agent doing tasks. Bot-made "human" data would ruin the model.
- **Adults who agreed to the consent line only.** Nothing personal is recorded, only timings.
- Using a **mouse for some people and the trackpad for others** is great. So is using Chrome for some and Edge for others.
- Stuck page? Go to **http://127.0.0.1:8000/start?switch=1** and re-enter the **same** code.

Check progress any time (in a second terminal):

```powershell
.venv\Scripts\python -m eval.datastats
```

## 5. Send the data to Jash

```powershell
.venv\Scripts\python -m tools.export_human_sessions --letter P
```

This prints how many sessions it packed per code, then the path of a zip in `exports\`. **Send only that zip** to Jash (WhatsApp or Drive). Don't send anything else, and never send any `.env` file.

You can export several times. Jash's merge skips sessions it already has, so re-sending is harmless.

## Targets

| | Minimum | Great |
|---|---|---|
| People per laptop | 4 | 8+ |
| Tasks per person | 8 | 10–12 |

For each letter, the highest-numbered person is kept aside for the final honest test. That's why at least 4 people per laptop matters.
