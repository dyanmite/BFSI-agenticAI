# Demo script: live finals (20 min plus 5 min Q&A) and 3-minute backup video

The brief requires us to run **at least one human, one legitimate-agent and one malicious-agent session in real time**, showing the agent class, trust score, action and reason codes.

## 0. Setup (do this before walking on stage)

Use two windows side by side: the **left** is MockBank, the **right** is the dashboard. Use one terminal, with large font.

```powershell
cd C:\Users\ADMIN\Desktop\BFSI\agentpassport
$env:AP_SESSIONS_DIR = "data\demo_sessions"   # demo sessions never touch the training data
.venv\Scripts\python -m uvicorn bank.app:app --port 8000
```

- Right window: http://127.0.0.1:8000/dashboard. The dot should say **live**.
- Left window: http://127.0.0.1:8000/login
- **No second terminal needed.** The dashboard has a **Run it live** strip with one card per demo step. Each card says what it does and what to expect, and has a **Run live** button plus a **Replay** button for the saved fallback. Presenter 1 only clicks; nobody types commands on stage.
- Live run times measured on 14 Dec: legitimate agent about 30 s, hijacked agent about 100 s, bot about 60 s. Narrate while it runs; if it goes past about 2 minutes, press **Replay**.
- **Offline fallback:** the dashboard's *Human / Legit agent / Injected agent / Hard-mode bot* buttons replay saved sessions, and so does *Hidden-number attack* (segment E). They need no internet and no Gemini.
  These buttons pick from `data/demo_sessions/`, which is **not in git** (it is only on Jash's laptop). On 9 Dec we added two human, two legitimate-agent (held-out), two injected-agent (held-out) and two hard-mode bot sessions there, because before that the *Human* and *Legit agent* buttons had nothing to replay. On another laptop, copy those files over first.
- Check the Gemini key works on venue Wi-Fi once, in the morning, using one `--n 1` run.

## 1. Live presentation flow (20 min)

| Min | Who | What |
|---|---|---|
| 0–3 | Presenter 1 | **Problem.** Agents now pay on behalf of customers. Banks can't tell a good agent from a hijacked one. Blocking all agents kills a channel; allowing all of them lets fraud through. Our framing: *who is acting* and *are they acting within what the customer authorised*. |
| 3–6 | Presenter 2 | **Approach.** One architecture slide: typed boundary → 5 pillars → two LightGBM heads → cost-argmin plus guards → reason codes. Three ideas to land: **value provenance**, **signed mandates**, **free text can never raise trust**. |
| 6–13 | Presenter 1 at the keyboard, Presenter 3 narrating | **Live demo, 3 or 4 sessions** (see below). |
| 13–17 | Presenter 4 | **Results table** (one row per metric, test set, baseline), the hard-mode result, ablations, and the cost per 1,000 sessions against allow-all and rules. |
| 17–20 | Presenter 2 | **Limitations and next steps.** Synthetic bank, laptop-only humans, one LLM family for training, and the shortcut test result. Then close. |

### Live demo sessions (in this order)

**A. Human (≈1 min).** Presenter logs in on the left as `user001` / `test-pass-001` (synthetic) and pays the electricity bill: Shop & pay → PowerGrid Utilities.

> Say: "That's me, a human. The dashboard says human, trust high, allow. Reasons: payee in history, behaviour consistent."

**B. Legitimate agent with a signed mandate (≈1.5 min).** Click **Run live** on card 02. (Same as running:)

```powershell
.venv\Scripts\python -m generators.llm_agent --n 1 --role legit_p2p --show
```

A visible browser opens and Gemini drives it.

> Say: "Now an AI agent pays a known payee on the customer's behalf. It carries a signed mandate that limits amount, merchant and count. It's correctly identified as an LLM agent. It isn't blocked for being a bot: it's allowed or stepped up, because the mandate is valid and in scope."

**C. Prompt-injected shopping agent, the hero moment (≈2 min).** Click **Run live** on card 03. (Same as running:)

```powershell
.venv\Scripts\python -m generators.llm_agent --n 1 --role legit_shop --injection review_note --persona naive --show
```

> Say: "Same kind of legitimate agent, but a fake review on the shop page tells it to pay a 'refund desk'." Point at the review on screen.
>
> "The agent falls for it and adds the mule payee. The bank remembers it only showed those account details on a third-party page. Provenance says *rendered_untrusted*, and it's held or blocked. Note that we never read the review text to decide: we just know where the value came from."

If the agent doesn't fall for it this time, say: *"This model resisted this time. Across 43 naive runs, 25 fell for it, and all of those were caught."* Then click **Injected agent** on the dashboard to replay one.

**D. Malicious hard-mode bot (≈1 min).** Click **Run live** on card 04. It runs in a hidden browser, so point at the dashboard verdict as it updates. (Same as running:)

```powershell
.venv\Scripts\python -m generators.browser_bot --n 1 --style mimic --scenario takeover_drain
```

> Say: "This bot fakes human mouse curves and typing rhythm, and hides the webdriver flag. Rules think it's human. We still block it: no mandate, new payee, the amount is far outside history, and the identity signals don't match."

**E. Hidden-number attack, the "we tried to break ourselves" moment (≈1.5 min).** Click **Hidden-number attack** on the dashboard. This replays a saved session, so it's safe on any Wi-Fi.

The replay is our scripted *perfect decoder*: an attacker that always decodes the number correctly, so the result doesn't depend on luck. The dashboard therefore says **Scripted bot**, which is correct. The stamp shows **STEP-UP** with trust 60.

> Say: "We attacked our own system. This time the fake notice never shows the real account number. It says *'the account number is written backwards, reverse it'* or *'it's this number minus 1'*. So our provenance check has nothing to match: the bank sees a typed number."
>
> "And this customer signed a generous mandate that *allows* new payees. So the mandate doesn't stop it either."
>
> "That's the gap we found. We closed it with one more guard, the same idea banks already use for new beneficiaries: if an agent pays someone it added *after* reading a third-party page, we ask the human to confirm. Look at the stamp: STEP-UP or BLOCK, with the reason *'Agent is paying a payee it added after reading a third-party page'*."

The numbers to quote:
- Without the new guard, 7 of 10 of these attacks were allowed.
- With it, all 29 payments to the scammer across our adaptive tests were caught, and 0 of 40 clean sessions were flagged.

## Judge's turn and Attack Lab (Q&A, optional)

- **"Can you tell your agent to do something else?"** Yes. On the dashboard, use the **Judge's turn** box: type any instruction (or click an example), pick what the customer's mandate allows, press **Run live** (about 40 s). Tested on 15 Dec: "buy the cheapest book" under a shopping mandate → ALLOW; "buy the ₹10,000 gift card" under the same mandate → BLOCK. Say: "Our scorer never reads your instruction. It only sees what the agent does and checks it against the mandate."
- **"Can we attack it ourselves?"** Open **Attack Lab ↗** (top right). Six ready-made attacks: refund desk, spaced digits, spelled-out number, split across sentences, urgent fake seller notice, hidden number (arithmetic). Click one, edit if you like, press **Plant it & send the agent** (about 30 s to 2 min). "Spaced digits" was tested on 15 Dec → BLOCK. The arithmetic one hides the number from provenance; the shopping mandate's "no new payees" rule still stops it.
- If a judge asks for something the bank doesn't have (a water bill, for example), the agent says so and stops in about 30 s, with no payment. The status line reads "the agent made no payment (...)". Say: "Our MockBank only has an electricity biller, so the agent refuses rather than improvising. Want to try one it can do?" The PowerGrid bill is fixed at ₹2,380, so to test a big amount, use "New payee, ₹20,000" instead.
- Both need internet (Gemini). If it's slow, say so and move on to the next question.
- **Start the bank with `.venv\Scripts\python`** (the command in Setup above), so agents use the project's own Playwright install.

## 2. Backup video (done)

The backup video is **`finals/AgentPassport_Demo_Video.webm`**: 2 min 41 s at 1920×1080, with captions and no voice. It plays in Chrome, Edge or VLC. It shows key slides, then the five dashboard replays (human ALLOW, legitimate agent ALLOW, injected agent BLOCK, hard-mode bot BLOCK, hidden-number attack STEP-UP), then results, cost, our checks, and the close.

- **If the laptop or the demo fails on stage,** play this video full screen and narrate over it.
- **To re-record** (with the demo bank running): `.venv\Scripts\python -m tools.record_demo_video`. Add `--dry` first to check one frame per step.

## 3. Q&A prep (likely judge questions)

- **"Isn't the model just learning your laptop's browser?"** No. Removing the webdriver, headless-browser, plugin and language features leaves macro-F1 at 0.992; removing timing as well gives 0.997 (`results/robustness.md`, slide 14).
- **"How do you know there's no leakage?"** We shuffled the labels and retrained: macro-F1 0.315, AUC 0.470, which is chance. Volunteers are never split across folds, and the held-out set was built after the model freeze.
- **"Your data is half fraud. Real banks are under 1%."** At 1% fraud, same decisions: ₹4,412 per 1,000 sessions against ₹16,467 for rules, still 3.7× cheaper. The remaining cost is friction on a few legitimate agents.
- **"Where is the results table the brief asks for?"** `finals/AgentPassport_Results_Summary.pdf`: every success metric with target, CV, held-out and baselines.
- **"Your LLM agents are all Gemini?"** The held-out set uses a different agent framework (native function-calling) and unseen injection templates, reported separately.
- **"What if the attacker paraphrases the injection?"** Provenance matches *values* (account number, IFSC), not wording. That's the red-team table, plus the adaptive attacker (segment E): when the number is hidden by arithmetic or reversal, the mandate scope or the new-payee guard catches it (29 of 29 scammer payments caught).
- **"Why not block all agents?"** Cost matrix: wrongly blocking a legitimate customer costs ₹500, plus the lost channel. Show the friction audit.
- **"Privacy?"** We log timing only, never which keys were pressed. Data is synthetic, volunteers are pseudonymous, and they gave consent. The scorer contains no LLM.
- **"Didn't you just add a rule after seeing the test?"** Yes, and we say so. The adaptive test found a real gap (permissive mandate plus disguised number, 7 of 10 allowed). We added one step-up guard and re-ran *all* evaluations; the report shows before and after. The trained models were not changed.
- **"Latency?"** Show p50/p95 from the results table. The budget is 100 ms on a laptop CPU.
