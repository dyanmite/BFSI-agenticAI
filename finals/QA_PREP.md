# AgentPassport: judge Q&A prep

Team Kadhai Paneer · finals, IIT Bombay · 5 minutes of Q&A after the 20-minute talk.

## How to answer

- **Answer in 20–30 seconds:** the answer first, then one number, then where it is ("slide 14", "results/robustness.md"). Stop there; if they want more, they'll ask.
- **Say limits before they do.** "Yes, that's a limitation, and here's what limits the damage" earns more trust than defending.
- **Don't guess.** "We didn't measure that. Here's how we would" is a fine answer.
- **One person answers.** Whoever owns the topic: problem and business (Presenter 1), architecture, mandates and provenance (Presenter 2), demo and dashboard (Presenter 3), data, results and evaluation (Presenter 4).
- **Never call Gemini our agent.** Gemini plays the customers' agents; our scorer has no LLM in it.

---

## 1. Big picture

**"In one sentence, what did you build?"**
A real-time scorer that tells a bank, for every payment, whether a human, a scripted bot or an AI agent is acting, how far to trust it (0–100), and whether to allow, step up, hold or block, with reasons an analyst can read, in under 10 ms.

**"What's new compared with normal bot detection?"**
Three things. (1) We separate *who* is acting from *whether it's allowed*, so a legitimate agent passes and a hijacked one is stopped. (2) Value provenance: the bank remembers where every account number it showed came from, so a prompt-injected payee is caught by its origin, not its wording. (3) We pick the action that minimises the bank's own rupee cost, not a fixed threshold.

**"Why not just block all bots and agents?"**
Wrongly blocking a legitimate customer costs ₹500 in the brief's matrix, plus the lost channel. Agentic commerce is coming; banks need to let good agents through. In our data, 225 legitimate AI-agent sessions would have been blocked.

**"Why should a bank trust an AI agent at all?"**
It shouldn't trust the agent, it should trust the customer's signed permission. The mandate (our passport) says what the agent may do: amount, merchants, number of payments, new payees, expiry. We verify it on every payment.

**"Who would deploy this?"**
The bank, in front of the payment API and the online banking web app. It needs the session event log (the bank already has most of it), the mandate if one is presented, and the bank's own record of what it rendered on which page.

---

## 2. Data

**"Where did your data come from?"**
We built it: 1,001 training sessions and 90 held-out sessions on our own mock bank (MockBank) and marketplace (ShopStreet). There are 75 human sessions from 8 consenting volunteers, scripted bots (HTTP and Playwright, in instant, jitter and human-mimic styles) and Gemini-driven agents, both legitimate and malicious. The brief's minimum is 1,000 sessions with at least 50 human.

**"How are sessions labelled?"**
From what actually happened, never from our features. The generator knows what it set out to do, and the bank records the outcome. For example, an agent is labelled prompt-injected only if it actually tried to pay a known mule account.

**"What's in the held-out set, and how is it unseen?"**
90 sessions built *after* the model freeze, with the commit hash logged. It has an unseen agent framework (Gemini native tool-calling instead of page reading), unseen injection wording, and an unseen human volunteer (P04). It was never used for training or tuning.

**"Isn't 75 human sessions too few?"**
It's above the brief's minimum of 50, but yes, it's small and it's our clearest limitation. Humans were 8 people on a few laptops. That's why the policy never hard-blocks on behaviour alone: step-up is the default friction.

**"How did you collect human data, and what about privacy?"**
Volunteers did short banking tasks on the mock bank with written consent, under pseudonymous codes. The logger records timings and event types only, never which keys were pressed or what was typed. No real customer data anywhere.

**"Is the data balanced? Your data is half fraud."**
About 53% of sessions are fraudulent, far above real life. So we re-weighted to a realistic 1% fraud rate with the same decisions: ₹4,412 per 1,000 sessions against ₹16,467 for rules. We're still 3.7× cheaper.

---

## 3. Features and the trust boundary

**"What features do you use?"**
50 engineered features in 5 pillars:
- **Identity:** mouse moves before clicks, clicks at exact element centres, typing-rhythm variation, fields filled with no keystrokes, gaps between actions (LLMs pause 1.5 s or more to think), webdriver and headless flags.
- **Delegation:** mandate present, valid, bad signature, expired.
- **Scope:** amount, total and count against the mandate's limits; merchant category and new payee allowed.
- **Consistency:** amount against the customer's history, new or unknown payee, risky merchant category, unusual hour.
- **Provenance:** where the payee's account number came from.

**"How do you tell an LLM agent from a scripted bot?"**
Scripted bots act in milliseconds and very regularly. LLM agents fill fields without keystrokes and pause for seconds between actions while the model thinks. Humans move the mouse, type irregularly and make small corrections. Type recall: bot 0.998, LLM 0.994 in CV.

**"What is the trust boundary?"**
Before scoring, we drop everything an attacker can write: payee names, memos, review text, the user-agent string. Only numbers, true/false values and values from fixed lists reach the model. So an attacker can lower trust by leaving evidence, but can never raise it with persuasive text. Unit tests enforce this (`tests/test_boundary.py`).

**"Can someone prompt-inject your scorer?"**
No. It contains no LLM and never reads text. There's nothing to inject into.

---

## 4. Models and decision

**"Which model and why?"**
Two LightGBM models (gradient-boosted trees): a 3-class *type* head (human, bot, LLM) and a binary *intent* head (P(fraud)). Trees suit small tabular data, score in milliseconds on a CPU, and give exact per-feature explanations (TreeSHAP). Settings: 200 trees, learning rate 0.05, 15 leaves.

**"Why two models instead of one?"**
Type is not intent. A legitimate shopping agent and a hijacked one look the same behaviourally. One tells you *who*, the other *whether it's fraud*. Blending them is how bot detectors end up blocking good agents.

**"Why not deep learning or an LLM?"**
About 1,000 sessions of tabular features: trees beat neural nets here, run in milliseconds, and explain themselves. An LLM in the scorer would be slow, costly and itself prompt-injectable.

**"Are your probabilities calibrated?"**
Yes. The intent probability is calibrated with isotonic regression fitted on out-of-fold predictions. It matters because the cost formula multiplies by it: "5% fraud" must really mean 5%.

**"How do you choose the action?"**
For each action we compute expected cost = P(legit) × friction cost + P(fraud) × the share of the amount lost, using the brief's matrix, then pick the cheapest. Then five hard guards can only make it stricter, never softer.

**"Walk me through the cost maths." (whiteboard)**
With P(fraud) = 5% on a ₹50,000 payment: allow costs ₹2,500, step-up ₹769, hold ₹392.50, block ₹475, so **hold**. The same 5% on a ₹500 payment: allow costs ₹25, the cheapest, so **allow**. The amount at risk changes the decision; a fixed threshold can't do that.

**"What are the guards?"**
1. Payee from third-party page text: at least hold.
2. Forged mandate signature: block.
3. Non-human moving money with no valid mandate: at least step-up.
4. Payment outside the mandate's scope: at least hold.
5. Agent paying a payee it added after reading a third-party page: at least step-up.

They cost ₹40 per 1,000 sessions in CV, and they're what stop attacks the model has never seen.

**"How is the trust score computed?"**
100 × (1 − P(fraud)), capped by the action: allow up to 100, step-up up to 60, hold up to 35, block up to 10. The number and the action can never contradict each other.

**"How are reason codes generated?"**
From TreeSHAP contributions of the intent model: each feature's push on P(fraud) maps to a plain sentence, ranked, plus any guard that fired. 100% of decisions have reason codes.

---

## 5. Mandates and provenance

**"What exactly is the mandate?"**
A compact JWS token signed with the customer's Ed25519 key, inspired by Google's Agent Payments Protocol (AP2). It names the agent, per-payment and total limits, number of payments, allowed merchant categories and payees, whether new payees are allowed, and expiry. The bank verifies the signature and checks validity at its *own* timestamp of the payment, so an old token can't be replayed.

**"What if the attacker steals the mandate?"**
"Today a stolen mandate only allows what the customer already allowed, inside the limits: any new payee or overspend still fails scope. The next step is binding the mandate to the agent's own key, like proof-of-possession tokens in OAuth, so a copied token is useless on its own. The mandate already names the agent, so this extends the format rather than replacing it."

**"How does provenance work?"**
The bank logs every value it renders on every page. When a payee is added, it asks where that account number came from: the customer's own history (safe), text on a third-party page like a ShopStreet review (`rendered_untrusted`), or typed fresh. It matches the *value*, the digits, name and IFSC, not the wording.

**"What if the attacker disguises the number?"**
Our red team (`results/redteam.md`) tried 10 disguises: spaced digits, dashes, words between digits, split across two reviews, spelled-out digits, zero-width characters, full-width digits and so on. 9 of 10 were traced. The miss is arithmetic ("account is N minus 1"), because the number never appears on the page. Then the mandate's scope or the fifth guard catches it.

**"Doesn't provenance need the bank to see the third-party page?"**
In our prototype the marketplace sits with the bank, so the bank sees what was rendered. In real life a third-party site isn't the bank's. Two routes: the agent platform shares a "what I read" trace (AP2-style flows already carry context), or the bank uses only what it rendered itself plus the mandate and new-payee guard. That's in our limitations.

**"Couldn't you have just added a rule after seeing the test?"**
We did, and we say so. Our adaptive attack found a real gap: disguised number plus a mandate that allows new payees, where 7 of 10 got through. We added one guard (new payee after reading a third-party page needs the customer's confirmation), re-ran every evaluation, and report before and after. It costs ₹0 on legitimate sessions. Because we designed it after seeing the attack, its 10/10 isn't an independent test; a fresh attacker round would be.

---

## 6. Evaluation and results

**"How did you evaluate?"**
Group 5-fold cross-validation on 1,001 sessions, with a volunteer never split across folds, plus the sealed 90-session held-out set. We compare against allow-all and a rule-based baseline, as the brief asks.

**"What are your main numbers?"**
CV macro-F1 0.992 (95% CI 0.983–0.999), hard-mode F1 0.990, ROC-AUC 1.000. Expected cost ₹2,088 per 1,000 sessions against ₹99,074 for rules and ₹1.63 crore for allow-all. Latency p95 8.5 ms. Held-out: macro-F1 1.000, cost ₹0 against ₹17,111 for rules, 0 of 68 legitimate sessions flagged.

**"Your scores are perfect. Isn't that suspicious?"**
We tested exactly that. Shuffled labels drop to chance (F1 0.315, AUC 0.470), so there's no leakage. Removing the easy browser flags leaves F1 at 0.992, so it isn't fingerprinting. The fraud catches lean on near-deterministic checks (provenance, signatures, scope), not statistical guesses. And 1.000 on 90 sessions means "no errors observed", not perfection.

**"What's hard mode?"**
Bots and agents built to look human: curved mouse paths, human typing rhythm, random pauses, webdriver flag hidden. Rules score 0.000 on them; we score 0.990 in CV (201 sessions) and 1.000 on held-out (26 sessions).

**"What do the ablations show?"**
Removing identity drops F1 to 0.918: identity tells you *who*. Removing scope nearly triples cost (₹6,094), consistency ₹3,986, delegation ₹3,087, provenance ₹2,458: those save the money. You need both halves.

**"Why is your cost lower without identity (₹1,449)?"**
Because without identity the model stops stepping up some legitimate agents, which cuts friction. But it can no longer tell human, bot and LLM apart, and the brief asks for that. Cost alone isn't the goal.

**"How much friction do real customers get?"**
Humans: 12.3% got some friction, mostly step-ups, and only 1.5% were held or blocked. Legitimate AI agents: 2.2%. Payments of ₹10,000 or more: 67% (n = 12), because the cost matrix makes large unusual payments worth a check.

**"Is latency really under 100 ms?"**
p50 4.2 ms and p95 8.5 ms on a laptop CPU, measured while other work ran on the same laptop. Idle, p95 is 2.8 ms. That includes feature extraction.

**"Where is the results table the brief asks for?"**
`finals/AgentPassport_Results_Summary.pdf`: every success metric with target, CV, held-out, baselines and met/not met.

---

## 7. Robustness and attacks

**"What if attackers know your features?"**
That was our adaptive attack: an attacker that knows provenance matches values and hides the number. 29 of 29 payments to the scam account were caught, by mandate scope or the new guard. Behaviour can be faked; a valid signature and a clean origin for the payee can't.

**"What about an agent replaying real human mouse and keyboard recordings?"**
Identity features would weaken. But delegation, scope and provenance don't depend on behaviour, so a hijacked payment still fails them. That's why we don't rely on "looks human".

**"Your LLM agents are all Gemini. Will it generalise?"**
That's a limitation. The held-out set changes the framework (native tool-calling) and the injection wording, not the vendor. The behavioural tells (no keystrokes, seconds-long pauses) come from how LLM agents operate, not from Gemini specifically, but we haven't tested Claude- or GPT-based agents.

**"What about APP scams?"**
"We focused on agent-enabled fraud: account takeover, mule payees, gift-card cash-out and prompt injection. In an APP scam the customer is the one paying, so our consistency checks (new payee, unusual amount against their history) still apply. Simulating socially engineered agents is our next typology."

**"What if the attacker sends many small payments under the limit?"**
The mandate caps the total and the number of payments, not just each payment. Count and total ratios are scope features.

---

## 8. Production and scale

**"How would this run at a real bank?"**
The scorer is a stateless Python function: session events in, decision out. Put it behind the payment API, score at each money-moving event, and keep the per-customer history in the bank's existing store. At under 10 ms per score on one CPU core, horizontal scaling is simple. We'd add model monitoring and periodic retraining on confirmed fraud labels.

**"How would you retrain or handle drift?"**
Labels come from outcomes (confirmed fraud, chargebacks, step-up results). Retrain on a schedule, keep a sealed recent held-out set, and watch the calibration. Guards and mandate checks don't drift because they're rules.

**"What does the bank need to change?"**
Three things: log client events (a small JS logger, timings only), accept and verify mandates from agents, and record what it rendered where (for provenance). The cost matrix is configurable per bank.

**"Is it explainable enough for a regulator or auditor?"**
Every decision carries ranked plain-language reasons, the pillar that produced each, the expected cost of every action, and any guard that fired. The model is a tree ensemble with exact SHAP contributions, not a black box.

---

## 9. Tools and rules

**"Did you use paid APIs?"**
Yes, declared. The Gemini API (3.5 Flash-Lite) was used only to *generate* agent sessions: the agents being tested. Every call is logged in `data/llm_usage.csv`. The scorer itself uses no paid API and runs fully offline from our code.

**"Can we reproduce your results?"**
Yes. Seeds are fixed, keys are derived from a public seed, the generators, data and labels are in the repo, and the README lists the exact commands. The model commit hash is logged in `models/meta.json`.

---

## Limitations and next steps (say them before the judges do)

Name the limit, say what already limits the damage, then give the next step. Keep each to about 15 seconds.

| Limitation | What already limits the damage | Next step |
|---|---|---|
| **A stolen mandate is not bound to the agent's key** | It only allows what the customer already allowed; a new payee or overspend still fails scope | Bind the mandate to the agent's key (proof of possession, as in OAuth), so a copied token is useless alone |
| **APP scams and synthetic-identity onboarding not simulated** | In an APP scam the customer pays; consistency checks (new payee, unusual amount) still apply | Add socially engineered agents and onboarding bots as new typologies |
| **Small human sample** (75 sessions, 8 volunteers, few laptops) | The policy never hard-blocks on behaviour alone: step-up is the default friction | More volunteers, more devices, accessibility tools (screen readers, voice input) |
| **All LLM agents are Gemini** | Held-out changes the framework and the injection wording; the behavioural tells come from how LLM agents work | Test agents built on Claude, GPT and open-source models |
| **Small held-out set** (90 sessions, no scripted bots) | Cross-validation on 1,001 sessions with confidence intervals; shuffle and shortcut checks | A larger held-out set from a new team member, including bots |
| **The new-payee guard was added after our adaptive test** | We say so, re-ran every evaluation, and it costs ₹0 on legitimate sessions | A fresh, independent attacker round |
| **Provenance needs to know what the agent read** | In our prototype the bank renders the marketplace; the mandate and new-payee guard work without it | Agent platforms share a "what I read" trace with the bank, alongside the mandate |
| **Synthetic bank and principals** | Built to the brief's rules; everything is reproducible from the repo | A pilot on a bank's sandbox with real (consented) traffic |

**Closing line if asked "what would you do next?":** "Bind mandates to the agent's key, add APP-scam and onboarding typologies, and test agents from other vendors. The architecture doesn't change; each is a new feature or a new guard."

---

## Numbers to know cold

| What | Number |
|---|---|
| Sessions | 1,001 training + 90 held-out; 75 human from 8 volunteers |
| Features / pillars | 50 / 5 |
| Macro-F1 (CV) | 0.992 (CI 0.983–0.999); rules 0.623 |
| Hard-mode F1 (CV) | 0.990; rules 0.000 |
| ROC-AUC / PR-AUC | 1.000 / 1.000 |
| Cost per 1,000 (CV) | ₹2,088 · rules ₹99,074 · allow-all ₹1.63 crore |
| Cost at 1% fraud | ₹4,412 · rules ₹16,467 |
| Held-out | F1 1.000 · cost ₹0 · rules ₹17,111 · 0/68 legit flagged |
| Latency p50 / p95 | 4.2 / 8.5 ms (budget 100 ms) |
| Shuffled labels | F1 0.315, AUC 0.470 (chance) |
| Injection success on agents | naive persona 25/43, careful 0/49 |
| Adaptive attack | 29/29 caught; permissive mandate 3/10 → 10/10 after guard; 0/40 clean flagged |
| Red team disguises | 9/10 traced by provenance; arithmetic caught by mandate or guard |
| Human friction | 12.3% any, 1.5% hold or block |
