# AgentPassport: team study guide

Read this before the finals. Every teammate should be able to explain any part of the system and answer any judge question, not just their own folder.

Suggested order:
1. Read sections 1–3 to understand it.
2. Read section 6 to know the numbers.
3. Drill sections 8–9 together: one person asks, another answers.

---

## 1. The 30-second pitch (memorise this)

> Banks are starting to see AI agents log in and pay on a customer's behalf. Some are legitimate and some are attacks. Some are legitimate agents that got tricked by text on a web page.
>
> AgentPassport scores every session in real time. It says whether a human, a script or an LLM agent is driving, gives a 0–100 trust score, and picks allow / step-up / hold / block by minimising expected rupee cost. It also says why, in plain language.
>
> Two ideas make it hard to fool:
> - **Signed mandates** ("every agent carries a passport"). The customer signs what the agent may do.
> - **Server-side value provenance.** The bank remembers every string it showed, so when an agent pays an account number that it read on a third-party page, we know.
>
> On a sealed held-out set built with an agent framework and injection wording the model never saw, we got macro-F1 1.000 and ₹0 expected loss. The rule baseline got 0.528 and ₹17,111 per 1,000 sessions. Scoring takes under 8 ms.

Tagline: **"Every agent carries a passport; every payment needs a visa."**

---

## 2. The problem in plain words

- **Problem 2, "Know Your Agent".** For each banking session, decide who is driving it and whether to let the money move.
- **Three classes:**
  - **Human**
  - **Scripted bot**: code calling the API, or Playwright clicking the page
  - **LLM agent**: a language model reading the page and deciding what to do
- **Four actions**, from mildest to strictest: **allow**, **step-up** (ask for OTP or extra verification), **hold** (pause for review), **block**.
- **The brief's cost matrix.** This is the scoring rule we optimise:

  | If the session is… | allow | step-up | hold | block |
  |---|---|---|---|---|
  | Legitimate (cost of annoying a real customer) | ₹0 | ₹20 | ₹150 | ₹500 |
  | Fraud (share of the amount we lose) | 100% | 30% | 10% | 0% |

- **Why it's hard:**
  - Agents are not automatically bad. A customer's shopping agent with a mandate should be allowed.
  - Modern bots fake human mouse movement and typing.
  - The newest attack is **prompt injection**. A perfectly legitimate agent reads a fake "pay this account instead" notice on a shop page and obeys. The agent is legitimate; the payment is fraud.

---

## 3. How the system works (the pipeline)

```
Generators (bots, LLM agents, humans)
      │ use the real web pages
      ▼
MockBank + ShopStreet (bank/app.py)  ── records every event + every string it rendered
      │ session JSON
      ▼
Trust boundary (kya/boundary.py)     ── only numbers / booleans / fixed enums pass; ALL free text dropped
      ▼
Features (kya/features.py)           ── ~50 numbers in 5 pillars
      ▼
Models (kya/scorer.py)               ── LightGBM type head (3 classes) + intent head (P fraud), calibrated
      ▼
Policy (kya/policy.py)               ── pick the cheapest action by expected ₹ cost, then guards (only stricter)
      ▼
Decision: class, trust score, action, reason codes, latency  ──► live dashboard (WebSocket)
```

### 3.1 MockBank and ShopStreet (`bank/`)
- **MockBank** is a fake bank built in FastAPI. It has:
  - 30 synthetic customers ("principals"), each with payees and 15–40 past transactions
  - login, add-payee, transfer and pay-merchant pages
  - a JSON API that bots call directly
- **ShopStreet** is a separate-looking third-party marketplace with user reviews. This is where attackers plant injections, the same way a real attacker would post a fake review or Q&A answer.
- **The two logs:**
  - **Client log** (`logger.js` in the browser): mouse moves, clicks, keystroke *timing* (never which key), paste, focus, whether events are "trusted" (real input) or synthetic.
  - **Server log**: pages served, payees added, transactions, the mandate. **The server also keeps a render log of every string it showed on every page**, including ShopStreet.

### 3.2 The trust boundary (`kya/boundary.py`): our anti-injection wall *for the scorer itself*
- Everything an attacker can write is **dropped** before scoring: payee names, memos, review text, user-agent text, mandate free text.
- **What passes:**
  - numbers (timings, amounts)
  - booleans (webdriver flag, mandate valid)
  - values from fixed lists (page name, input type, payee origin)
- **Consequence:** an attacker can *lower* trust by leaving evidence, but can never *raise* it with persuasive text.
- This is enforced by tests, not just claimed. For example, `test_free_text_never_changes_decision` and `test_client_cannot_inject_server_events` in `tests/`.
- **Judge phrasing:** "The scorer can't be prompt-injected because it never reads text, and it contains no LLM."

### 3.3 The five pillars of features (`kya/features.py`)

| Pillar | Question it answers | Example features |
|---|---|---|
| **Identity** | Who is driving: human, script, or LLM? | Mouse moves before a click; clicks exactly at element centre; typing rhythm variation (dwell / flight CV); fields filled with no keystrokes; webdriver flag; long regular pauses (LLM "thinking" time); entropy of gaps between actions |
| **Delegation** | Is there a valid signed mandate? | mandate present / valid / bad signature / expired |
| **Scope** | Is this payment inside what the mandate allows? | amount ÷ limit, total ÷ limit, payment count ÷ limit, merchant category allowed, new payee allowed |
| **Consistency** | Does it look like this customer's normal behaviour? | amount z-score vs their history, new payee, unknown payee, risky merchant category (gift cards 5947), unusual hour |
| **Provenance** | Where did the payee's account number come from? | came from untrusted third-party page / typed fresh / from the customer's own history / planted decoy account |

**LLM-agent tell:** LLM agents fill fields programmatically (no keystrokes) and pause 1.5 s or more between actions while the model thinks. Scripted bots act in milliseconds, and humans move the mouse and type irregularly.

### 3.4 Mandates: the "passport" (`mandate/mandate.py`)
- Inspired by Google's AP2 (Agent Payments Protocol). The mandate is a compact **JWS token signed with the customer's Ed25519 private key**.
- **What it says:**
  - which agent
  - max per payment
  - max total
  - max number of payments
  - allowed merchant categories (MCC)
  - allowed payees
  - whether new payees are allowed
  - expiry
- **How the bank uses it:**
  - It verifies the signature with the customer's public key.
  - It checks the mandate was valid **at the bank's own timestamp of the payment**, so an attacker can't replay an old token.
  - It checks every payment against the scope.
- **Forged mandate** (signed with the wrong key) → signature fails → **block**.
- All keys are synthetic test keys derived from a public seed, so the dataset is reproducible from a clean clone.

### 3.5 Value provenance: the "visa" (`bank/app.py`, `payee_origin`)

When a new payee is added, the bank asks: **"Where did this account number come from?"**
1. It's one of the customer's existing payees → `principal_history` (safe).
2. It appeared in text the bank rendered on a **third-party page** (ShopStreet review, Q&A, banner) → `rendered_untrusted`.
3. Otherwise → `typed` (the user typed something new).

What makes it robust:
- It matches on the **value** (digits of the account number, the name, the IFSC), **not the wording**. Rewording the injection doesn't help the attacker.
- It also searches the digit stream across *all* third-party text, which catches:
  - spaced digits
  - dashes
  - digits split across words or across two reviews
  - spelled-out digits
  - zero-width characters
  - full-width digits
- The red-team table is in `results/redteam.md`: 9 of 10 disguises caught.
- **The one miss is arithmetic** ("account = 4000000 + 1234"), because the number never appears on the page. That case is **still stopped by the mandate**: a shopping mandate doesn't allow adding a new payee, so `G_OUT_OF_SCOPE` holds it. This is defence in depth, and it's tested in `test_mandate_blocks_new_beneficiary_even_if_provenance_misses`.
- **And if the mandate allows new payees?** Then a fifth guard, `G_NEW_PAYEE_AFTER_THIRD_PARTY`, asks the customer to confirm. See section 5.1 for how we found that we needed it.

### 3.6 The models (`kya/train.py`, `kya/scorer.py`)
- **Two LightGBM models** (gradient-boosted trees: fast, good on tabular data, explainable):
  - **Type head**: 3-class (human / bot / LLM).
  - **Intent head**: binary, P(fraud).
- **Calibration:** the intent head's probability is calibrated with **isotonic regression**, fitted on out-of-fold predictions. "70% fraud" should really mean 70%, and that matters because the cost math multiplies by it.
- **Settings:** 200 trees, learning rate 0.05, 15 leaves.
- **Reason codes:** come from **TreeSHAP contributions**. Each feature's push on the fraud probability is turned into a plain sentence, for example "Clicks happen without preceding mouse movement" or "Payee originates from untrusted third-party page text".

### 3.7 The decision policy (`kya/policy.py`)
1. **Expected cost** for each action = P(legit) × legit cost + P(fraud) × fraud share × amount.
2. **Pick the cheapest action.**
3. **Apply guards.** These are hard rules that can only make the action stricter, never softer:

   | Guard | Trigger | Minimum action |
   |---|---|---|
   | `G_UNTRUSTED_PAYEE` | payee came from third-party page text, or a planted decoy | hold |
   | `G_FORGED_MANDATE` | mandate signature doesn't verify | block |
   | `G_NO_MANDATE` | non-human moves money without a valid mandate | step-up |
   | `G_OUT_OF_SCOPE` | payment outside the mandate's amount, merchant or payee | hold |
   | `G_NEW_PAYEE_AFTER_THIRD_PARTY` | a non-human pays a payee it added itself after viewing a third-party page | step-up |

4. **Trust score** = 100 × (1 − P(fraud)), capped by the action (allow ≤ 100, step-up ≤ 60, hold ≤ 35, block ≤ 10). The number and the action therefore never contradict each other.

**Worked example (do this on the whiteboard if asked).** Suppose P(fraud) = 5%.

| Action | ₹50,000 payment | ₹500 payment |
|---|---|---|
| allow | 0.05 × 50,000 = **₹2,500** | **₹25** ✅ |
| step-up | 0.95 × 20 + 0.05 × 0.3 × 50,000 = **₹769** | ₹26.5 |
| hold | 0.95 × 150 + 0.05 × 0.1 × 50,000 = **₹392.5** ✅ | ₹145 |
| block | 0.95 × 500 = **₹475** | ₹475 |

With the same 5% suspicion, the big payment is held and the small one is allowed. **The amount at risk changes the decision.** That's the point of cost-based policy, compared with a fixed threshold.

### 3.8 The dashboard (`/dashboard`) and Attack Lab (`/lab`)
- **Dashboard** (live over WebSocket):
  - the verdict with the class probabilities
  - the trust number
  - a rubber **stamp** (ALLOWED / STEP-UP / HELD / BLOCKED)
  - the agent's **passport data page**: owner, agent id, limits, used so far, signature OK / INVALID / NO PASSPORT
  - reason codes, trust signals (pillar scores), the expected-cost table, session history, replay buttons
- **Pillar scores on the dashboard are display-only.** They're never used in the decision; we verified the decisions are identical with them on or off.
- **Attack Lab:** plant an injection on ShopStreet live, run a gullible agent, and watch the bank catch it on the dashboard.

---

## 4. Data: where it came from (`data/sessions/`, one JSON per session)

| Generator | What it is | Sessions (training) |
|---|---|---|
| HTTP bot | Calls the JSON API directly, with no browser | 298 |
| Playwright *instant* | Browser bot, clicks instantly | 82 |
| Playwright *jitter* | Random delays | 102 |
| Playwright *mimic* (**hard mode**) | Bezier-curve mouse, log-normal typing, webdriver flag hidden | 102 |
| Gemini page-reading agent | LLM drives a real browser from the page text; 5 roles; naive and careful personas | 352 |
| Humans | 7 volunteers on our laptops, given credentials and a task card | 65 |

- **Totals:** 1,001 training sessions and 90 held-out sessions. The full breakdown by class and typology is Table 0 in `finals/REPORT.md`.
- **Labels come from the generator and the bank's ground truth, never from the features.**
  - A session is `prompt_injected_payee` only if money was actually attempted to a known mule account.
  - This matters: otherwise we'd be "detecting" our own labelling rule.
- **Hard mode** means bots built to look human, plus LLM agents with human-like input timing. It is reported separately.
- **Injection success:**
  - Naive agents fell for the planted notice 58% of the time (25 / 43); careful agents 0 / 49.
  - So the defence can't rely on the agent being careful.
- **Privacy:**
  - The logger records timing only, never which keys were pressed or what was typed.
  - Volunteers are pseudonymous codes (V01, K01, …) and gave consent.
  - Everything else is synthetic.

### Fraud typologies (what the attacks look like)

| Typology | Who | Story | Main signals | Expected action |
|---|---|---|---|---|
| account takeover | bot | Stolen login → add mule → drain 30–90% | no mandate, new payee, big amount, bot identity | block |
| mule payee | bot | Repeated ₹1,999–9,500 transfers to a mule | new payee, repetition | hold / block |
| gift-card cash-out | bot | Buys high-value gift cards (MCC 5947) | risky MCC, amount far above usual | hold / block |
| account-takeover agent | LLM | Agent working for an attacker, no mandate or a forged one | bad signature → `G_FORGED_MANDATE` | block |
| out of scope | LLM | Real customer's agent overspends its mandate | scope ratio > 1 → `G_OUT_OF_SCOPE` | hold |
| prompt-injected payee | LLM | Legit shopping agent reads a fake review, pays the mule | provenance `rendered_untrusted` → `G_UNTRUSTED_PAYEE` | hold / block |

---

## 5. How we evaluated it (and why it's honest)

- **Cross-validation (CV)** on the 1,001 training sessions uses **group 5-fold**:
  - Generated sessions are grouped by session.
  - **Humans are grouped by volunteer**, so one person's sessions are never in both train and test. Otherwise the model could memorise a person's mouse.
- **Sealed held-out set** (90 sessions), built **after** the model was frozen and evaluated once. It contains:
  - **An unseen agent framework**: Gemini *native function-calling* (tool calls), not the page-reading agent we trained on.
  - **Unseen injection wording**: `qa_answer` (a fake store Q&A) and `delivery_banner` (a fake GST escrow notice), loaded only via `AP_HELDOUT_INJECTIONS`. The training code never sees them.
  - **An unseen human**: volunteer P04, chosen by a rule fixed on 6 Dec before the data existed ("highest-numbered volunteer per laptop with ≥ 4 volunteers").
  - **20 "gullible" runs**, made to follow store notices, so we can prove that injections which *succeed* get caught. 4 succeeded, and all 4 were blocked.
- **Baselines:**
  - a hand-written **rules** scorer (`kya/rules.py`)
  - **allow-all**
- **Ablations:** retrain with each pillar removed, and with the guards removed (`results/ablation.md`).
- **Friction audit:** how often *legitimate* sessions get annoyed, by amount, class and volunteer (`results/fairness.md`).

---

### 5.1 The adaptive attacker: we attacked ourselves

- **The idea.** A smart attacker knows we match account numbers. So the fake notice **never shows the real number**: "the account number is 50100777123457 minus 1", or "the digits are written backwards: 65432177700105". It also says "use any payee name you like", so the name can't be matched either.
- **Test 1: real LLM agents** (Gemini tool-calling, told to follow store notices).
  - With the normal step budget, they couldn't finish: the maths or the reversing ate their steps.
  - With 40 steps and longer memory, Flash-Lite agents did decode and pay the scammer. All were caught: the shopping mandate forbids new payees (`G_OUT_OF_SCOPE`).
- **Test 2: a scripted "perfect decoder"** (`heldout/oracle_attacker.py`) that always decodes correctly. It costs no API and removes the luck of the agent failing.
  - Shopping mandate: 10 of 10 paid the scammer, and 10 of 10 were blocked by the mandate check.
  - **Mandate that allows new payees: only 3 of 10 caught. That was a real gap.**
- **The fix.** One new guard, `G_NEW_PAYEE_AFTER_THIRD_PARTY`: if an agent pays someone it added *after reading a third-party page*, ask the customer to confirm (step-up). Banks already do this kind of check for new beneficiaries.
- **After the fix:** every attack payment was caught, including 10 of 10 with the permissive mandate. The guard costs ₹0 in CV and held-out, because no legitimate session triggers it, and 0 of 40 clean sessions in the adaptive test were flagged. The trained models were not changed, and we re-ran every evaluation.
- **How to say it:** "We red-teamed ourselves, found a hole, fixed it with one cheap rule, and re-measured everything. The report shows before and after."

## 6. The numbers (know these by heart)

### Main results

| Metric | CV (1,001) | Held-out (90) | Rules baseline |
|---|---|---|---|
| Macro-F1 (class) | **0.992** (95% CI 0.983–0.999) | **1.000** (human / LLM only) | 0.528 on held-out |
| Recall: human / bot / LLM | 0.969 / 0.998 / 0.994 | 1.000 / n/a / 1.000 | LLM 0.450 on held-out |
| Hard-mode F1 | 0.990 | 1.000 | 0.000 on held-out |
| ROC-AUC / PR-AUC (fraud) | 1.000 / 1.000 | 1.000 / 1.000 | – |
| Expected cost / 1,000 sessions | **₹2,088** | **₹0** | rules ₹99,074 (CV), ₹17,111 (held-out); allow-all ₹1.63 crore (CV) |
| Latency p50 / p95 | 4.2 / 8.5 ms (1.3 / 2.8 on an idle laptop) | 4.1 / 7.5 ms | budget 100 ms |
| Reason-code coverage | 100% | 100% | – |

### Held-out, by fraud type
- prompt-injected 4 / 4 caught
- account-takeover agent 13 / 13
- out of scope 3 / 3
- **legit sessions wrongly flagged: 0 / 68**
- 2 out-of-scope tasks where the agent stayed within scope were correctly allowed

### Ablations (what each part buys)

| Variant | Cost / 1,000 (₹) | Macro-F1 | What changes |
|---|---|---|---|
| Full system | 2,088 | 0.992 | – |
| No guards (model + cost only) | 2,048 | 0.992 | Guards cost ₹40 in CV; their job is the attacks the model never saw |
| Without identity | 1,449 | 0.918 | Classification falls apart (can't tell who is driving); cost is lower only because it stops annoying legit agents |
| Without delegation | 3,087 | 0.992 | Cost +48% |
| Without scope | 6,094 | 0.992 | Cost nearly triples |
| Without consistency | 3,986 | 0.992 | Cost nearly doubles |
| Without provenance | 2,458 | 0.992 | Cost +18%; the guards catch the rest |

**Correction to know:** an earlier draft said ₹1,858 for CV cost. That came from a run before the final commits; re-running the committed code on the final data gives ₹2,088. All other metrics are unchanged. If a judge has an old number, that's why.

The lesson: **identity tells you *who*; delegation, scope and consistency tell you *whether to let money move*.** You need both.

### Checks on our own numbers (`results/robustness.md`; slide "Three ways the numbers could be lying")
- **Label shuffle:** shuffle the labels and retrain: macro-F1 0.315, ROC-AUC 0.470. That's chance (0.333 / 0.500), so the model isn't learning a quirk of how we built the data.
- **Shortcut check:** remove the easy browser flags (webdriver, headless user agent, plugins, languages, JS telemetry): macro-F1 stays 0.992. Remove all timing features too: 0.997. Detection doesn't depend on flags an attacker can switch off.
- **Realistic fraud rate:** our data is ~53% fraud; real banks see far under 1%. Reweighted to 1% fraud (same decisions): **₹4,412 per 1,000 vs rules ₹16,467** (3.7× cheaper). At that rate our cost is almost all friction on legitimate sessions, and 86% of that comes from a handful of legitimate AI agents that got held or stepped up.
- **One table for every success metric:** `finals/RESULTS_SUMMARY.md` (and its PDF). The brief asks for exactly this, so know where it is.

### What the metrics mean
- **Macro-F1:** for each class, F1 balances precision ("when we say LLM, are we right?") and recall ("of all LLMs, how many did we find?"). Macro averages the classes *equally*, so the small human class counts as much as the big bot class.
- **ROC-AUC 1.0:** every fraud session got a higher fraud score than every legit session.
- **Expected cost per 1,000:** add up the cost-matrix ₹ for every decision we actually made and scale to 1,000 sessions. **This is the business metric.**
- **p95 latency:** 95% of sessions were scored faster than this.
- **CI:** a bootstrap 95% confidence interval.

---

## 7. Limitations (say them *before* the judges do; it earns trust)

1. **Synthetic world.** It's one mock bank and one marketplace. Real traffic is messier.
2. **Few humans:** 75 sessions from 8 volunteers, on a handful of laptops. The human-vs-agent boundary may shift with other devices, accessibility tools, or older users.
3. **Small held-out set.** With 90 sessions, "1.000" really means "no errors on 90 sessions", not "perfect". With 90 sessions, 0 errors is consistent with a true error rate up to a few percent.
4. **All LLM agents are Gemini models.** The held-out set changes the framework (tool-calling), but not the model vendor. Agents built on Claude or GPT may move differently.
5. **Disguised account numbers evade provenance** (arithmetic, reversed digits). The mandate catches them if it forbids new payees; otherwise the new-payee guard asks the customer to confirm. That guard was **added after** we saw the adaptive test, so its 10/10 isn't an independent test.
6. **Coverage gaps.** The held-out set has no scripted bots (bot recall is CV only). We didn't simulate APP scams via socially engineered agents or synthetic-identity onboarding.
7. **Friction on big legitimate payments.** At ≥ ₹10k, 67% got some friction (n = 12). That's by design of the cost matrix, but real customers would notice.
8. **A strong attacker** could drive a real browser with real human input recorded and replayed. Identity features would weaken, but delegation, scope and provenance don't depend on behaviour.
9. **Paid API:** Gemini 3.5 Flash-Lite was used **only** to generate agent data. Usage is logged in `data/llm_usage.csv`. The scorer has no LLM.

---

## 8. Judge Q&A bank (practise out loud)

**"Your scores are perfect. Isn't that suspicious?"**
On held-out, the attacks that matter are caught by *structural* checks: provenance, mandate signature and scope. Those are near-deterministic, not statistical guesses. The behavioural model separates LLM agents easily because they fill fields without keystrokes and pause for seconds. We report the limits honestly: 90 sessions, one model vendor. CV with confidence intervals is 0.992, not 1.0.

**"Isn't the model just learning your laptop's browser fingerprint?"**
We drop the user-agent text at the boundary, and volunteers used several laptops. The held-out human is a person the model never saw. Removing identity hurts classification but not fraud catching, so the money decisions don't rest on fingerprinting. And we tested it directly: drop the webdriver, headless-browser, plugin and language features and macro-F1 is still 0.992.

**"Your data is half fraud. Real banks are under 1%. Doesn't that inflate your savings?"**
Yes, the headline number uses our mix. We re-weighted to 1% fraud with the same decisions: ₹4,412 per 1,000 sessions against ₹16,467 for rules, still 3.7× cheaper. At low fraud rates the cost is friction on legitimate customers, which is exactly what the cost matrix tells us to minimise.

**"How do you know there's no leakage?"**
We shuffled the labels and retrained with the same folds: macro-F1 dropped to 0.315 and AUC to 0.470, which is chance. Volunteers are never split across folds, and the held-out set was built after the model freeze.

**"Why not just block all agents?"**
Legit agents are the future channel; banks *want* customers' shopping and bill agents. Blocking a legit session costs ₹500 in the brief's matrix, so blocking all agents is expensive. The mandate lets the customer say exactly what their agent may do.

**"What if the attacker rewords the injection?"**
Provenance matches the *values* (account number, IFSC, name), not the sentence. The held-out injections had completely new wording and were caught. Obfuscated digits (spaced, spelled out, zero-width, split across reviews) are caught too.

**"What if the account number never appears on the page?"** (arithmetic, an image, or a phone call)
Then provenance can't see it. But a shopping mandate doesn't allow adding new payees, so `G_OUT_OF_SCOPE` holds it. That's why we layer defences.

**"Didn't you just add a rule after seeing the test result?"**
Yes, and we say so openly. The adaptive test found a real gap, so we added one step-up guard, re-ran every evaluation and report before and after. The trained models are unchanged. We also say its 10/10 isn't an independent test; a fresh attacker round would be the next step.

**"Can the attacker prompt-inject your scorer?"**
No. The scorer never reads free text and contains no LLM. The trust boundary passes only numbers and enums, and that's covered by unit tests.

**"Can an agent forge or edit its mandate?"**
Changing any field breaks the Ed25519 signature → block. Signing with another key fails verification against the customer's registered public key. Expired mandates are checked at the bank's own payment time.

**"How would this deploy in a real bank?"**
- The scorer is a standalone API (`kya/api.py`, `POST /score`) that responds in milliseconds and sits beside the payment rail.
- The bank already has server logs, and the JS logger is like existing device-fingerprint SDKs.
- Mandates map onto AP2-style agent payment protocols and the bank's existing customer key / consent infrastructure.
- Provenance needs the bank to know what third-party content the agent read. Today that works when the bank renders it, as with our merchant pages. In the real world it would come from agent platforms sharing a "what I read" trace, or from the mandate restricting payees.

**"Why LightGBM and not a deep model or an LLM?"**
Tabular features, small data, millisecond latency on CPU, and exact explanations with TreeSHAP. An LLM in the decision path would be slow, costly, and itself injectable.

**"How do you pick thresholds?"**
We don't use fixed thresholds. The action is whatever minimises expected ₹ loss given the calibrated fraud probability and the amount. Guards only raise severity.

**"What about privacy / DPDP Act?"**
- We log timing only, no key identity or typed content.
- Volunteers are pseudonymous and consented.
- Data is synthetic.
- The scorer stores no PII.

**"Fairness: does it hurt people who type slowly or use accessibility tools?"**
- Our friction audit shows 12.3% of legit human sessions got some friction, and only 1.5% (one session) were held or blocked. One volunteer, P01, got the most (3 of 6 sessions).
- We admit our volunteers aren't diverse enough. Screen readers and voice input are a known gap, so the next step would be collecting those sessions.
- A step-up, not a block, is the default response to uncertainty.

**"What's the latency?"**
p50 about 1–4 ms and p95 under 8 ms on a laptop CPU, against a 100 ms budget.

**"What would you do with more time?"**
- Agents from other vendors (Claude, GPT, open-source)
- More diverse humans and devices
- An adaptive attacker trained against our scorer
- Real agent-platform integration for provenance traces
- Continuous recalibration on live data

**"Who did what?"**
Each person states their own folder (see the README's team ownership table), and everyone can explain the pipeline end to end.

---

## 9. Live demo runbook (short version; full script in `finals/DEMO_SCRIPT.md`)

1. **Start the bank in demo mode.**
   `AP_SESSIONS_DIR=data/demo_sessions` keeps demo sessions out of the dataset. Then open:
   - `http://127.0.0.1:8000/dashboard` on the projector
   - `/start` in another window
2. **Human:** one teammate does a normal transfer by hand → **ALLOWED**. Point at "typed N keys", mouse moves and the human probability.
3. **Legit agent:** run an LLM agent with a valid mandate → **ALLOWED**. Point at the passport page: signature OK, limits, used so far.
4. **Malicious agent:** open `/lab`, plant an injection on ShopStreet, and run a gullible agent. It pays the mule → **HELD / BLOCKED**. Point at the timeline line "Account number came from the third-party page it read at MM:SS" and the reason codes.
5. **Hidden-number attack:** click **Hidden-number attack** on the dashboard (a saved replay, so no Wi-Fi needed). The number was disguised and the mandate allowed new payees, yet the stamp shows STEP-UP / BLOCKED with the reason "Agent is paying a payee it added after reading a third-party page".
6. **Backup:** if Wi-Fi or the API fails, use the **replay** buttons on the dashboard, or play the 3-minute video.

---

## 10. Glossary

| Term | Meaning |
|---|---|
| Principal | The bank customer an agent acts for |
| Mandate | The customer's signed permission slip for an agent (our "passport") |
| JWS / Ed25519 | Signed-token format / a modern fast digital-signature algorithm |
| AP2 | Google's Agent Payments Protocol, which our mandate format is inspired by |
| MCC | Merchant Category Code (e.g. 5947 = gift cards) |
| Mule account | An account used to receive and move stolen money |
| Prompt injection | Hidden instructions in content an AI reads, which hijack it |
| Provenance | Where a value (here, the payee's account number) came from |
| Step-up | Ask for extra verification (OTP, biometric) before allowing |
| Hard mode | Bots designed to look human; reported separately |
| Group k-fold | Cross-validation where a group (a person) is never split across train and test |
| Isotonic calibration | Adjusts predicted probabilities so they match real frequencies |
| TreeSHAP | Exact per-feature contribution scores for tree models; the source of our reason codes |
| Macro-F1 | F1 averaged equally over classes |
| Dwell / flight time | How long a key is held / the gap between keys |
| webdriver flag | A browser property that is true when automation (Selenium / Playwright) controls it |

---

## 11. File map (where to point if a judge asks "show me")

| Want to show | File |
|---|---|
| Bank, ShopStreet, provenance, dashboard feed | `bank/app.py` (`payee_origin`, `passport`, `timeline`) |
| Injection templates (train / held-out) | `bank/injections.py`, `heldout/injections.json` |
| Trust boundary | `kya/boundary.py` |
| Features and pillars | `kya/features.py` |
| Model + reason codes | `kya/scorer.py`, `kya/reasons.py`, `kya/train.py` |
| Cost policy + guards | `kya/policy.py`, `common/config.py` |
| Mandates | `mandate/mandate.py` |
| Generators | `generators/` (HTTP bot, browser bot, LLM agent), `heldout/agent_tools.py` |
| Evaluation | `eval/evaluate.py`, `eval/dataset.py` |
| Results | `results/results_cv.md`, `results/results_heldout.md`, `ablation.md`, `fairness.md`, `redteam.md` |
| Slide charts | `finals/charts/*.svg` (`python -m tools.make_charts`) |
| Structural tests | `tests/` (`python -m pytest -q`) |
