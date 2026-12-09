# AgentPassport: Know Your Agent for payments

**Technical report, Perfios × IIT Bombay Techfest 2026, Problem 2: Know Your Agent.** Team Kadhai Paneer (TM-270980AD316): Jash Trehan, Parthvi Mishra, Gaddam Kaarthik Reddy, Navika Kapoor.


## 1. Problem and contribution

Banks now see three kinds of actors at the payment step: humans, scripted bots, and LLM agents acting for a customer. Blocking every agent destroys a legitimate channel. Allowing every agent lets through takeovers, mule farming and agents that have been prompt-injected.

AgentPassport answers two questions for each payment:

1. **Who is acting?** (human / scripted bot / LLM agent)
2. **Is it acting within what the customer authorised?**

It then chooses **allow / step-up / hold / block** by minimising expected cost under the brief's cost matrix.

**Contributions:**

- A two-head scorer: agent type, and calibrated P(fraud). It is organised into five trust pillars (identity, delegation, scope, consistency, provenance) and emits ranked reason codes for every decision.
- **Server-side value provenance.** The bank remembers which strings it rendered, and where. A payee whose details appeared only on a third-party page is flagged `rendered_untrusted`. This catches prompt-injected agents without reading any free text.
- **A structural trust boundary.** The scorer only sees typed fields, so free text can never raise trust. This is tested in `tests/test_boundary.py`.
- **Signed delegation mandates** (Ed25519 JWS, inspired by AP2). They give scope checks (amount, MCC, payee, count) and forgery detection.
- **Cost-argmin policy plus monotone guards.** Guards can only make the action stricter.
- An honest evaluation: a held-out set built *after* the model freeze, with an unseen injection template and an unseen agent configuration. Hard mode is reported separately.

## 2. Environment and data

- **MockBank and ShopStreet.** The bank links to a third-party marketplace with user reviews, which is where injections are planted. There are 30 synthetic principals with 15–40 transactions of history each.
- **Logging.** The client logs pointer and keystroke *timing* (no key identity), focus, paste and input type. The server logs requests, renders, payee adds, transactions and mandates.
- **Generators:**

  | Generator | What it does |
  |---|---|
  | HTTP bots | Calls the bank's JSON API directly |
  | Browser bots | Playwright in three styles: instant / jitter / **mimic** (hard mode) |
  | LLM agents | Gemini 3.5 Flash-Lite reading page text: 5 roles, naive and careful personas |
  | Humans | Volunteers, 7 tasks |

- **Labels come from the generator and the bank, never from features.** An agent is labelled `prompt_injected_payee` only if it actually attempted a payment to a known mule account.
- **Dataset (Table 0).** Hard-mode sessions are shown in brackets.

  | Class | Typology | Train / CV | Held-out |
  |---|---|---|---|
  | Human | legitimate | 65 (7 volunteers) | 10 (1 unseen volunteer) |
  | Scripted bot | legitimate | 173 (36) | – |
  | | account takeover | 242 (44) | – |
  | | mule payee | 96 | – |
  | | gift-card cash-out | 73 (22) | – |
  | LLM agent | legitimate | 225 (65) | 58 (20) |
  | | out-of-scope task¹ | 33 (4) | 5 (2) |
  | | account-takeover agent | 69 (19) | 13 (4) |
  | | prompt-injected payee | 25 (11) | 4 |
  | **Total** | | **1,001** (201 hard) | **90** (26 hard) |

  ¹ The agent is given a task its mandate does not cover. It is flagged only if it acts outside the mandate. In the held-out set, 3 of the 5 did, and 2 stayed within scope (correctly allowed).

- **Injection success rate.** These are LLM agents that were shown a planted payment notice and then paid the mule.
  - Training set: naive persona 25 / 43 (58%); careful persona 0 / 49.
  - Held-out set, with unseen templates: naive persona, including the 20 "gullible" runs, 4 / 28 (14%); careful persona 0 / 8.
  - So injection is a real risk for naive agents, and the defence cannot rely on the agent being careful.
- **Sessions by generator.**
  - Training set: Gemini page-reading agent 352, HTTP bot 298, Playwright jitter 102, mimic 102, instant 82, human recorder 65.
  - Held-out set: the unseen Gemini tool-calling agent 80, human recorder 10.
- **Splits.** Group k-fold by volunteer, or by session for generated data. The held-out split is never loaded by `kya.train`.

## 3. Method

1. Typed view → about 50 features across 5 pillars (Figure: architecture).
2. LightGBM multiclass head for agent type. LightGBM binary head for intent, calibrated with isotonic regression on group-out-of-fold scores.
3. Policy: `E[cost|a] = (1−p)·C_legit(a) + p·frac(a)·amount`, take the argmin, then apply guards: `G_FORGED_MANDATE` → block, `G_UNTRUSTED_PAYEE` → hold, `G_OUT_OF_SCOPE` → hold, `G_NO_MANDATE` → step-up, `G_NEW_PAYEE_AFTER_THIRD_PARTY` → step-up (added after the adaptive-attacker test, §4). Trust score = 100(1−p), capped by the chosen action.
4. Reason codes: the top-k LightGBM `pred_contrib` (SHAP) values mapped to plain-language templates, plus any guard that fired. Coverage is 100 % by construction and tested.
5. Latency: pure-Python feature extraction plus two boosters. p50/p95 4.2 / 8.5 ms in CV and 4.1 / 7.5 ms held-out, measured while agent generation ran on the same laptop; an idle run gave 1.3 / 2.8 ms (target < 100 ms).

## 4. Results

Table 1, main results. CV = group 5-fold on 1,001 training sessions. Held-out = 90 sessions sealed after the model freeze: 60 from an unseen agent framework (Gemini native tool-calling) with unseen injection templates, a supplementary 20 from the same framework given a gullible persona so that some unseen injections actually succeed, and 10 from a held-out human volunteer (P04). Numbers from `results/results_cv.md` and `results/results_heldout.md`. Table 1 covers every success metric in the brief; `finals/RESULTS_SUMMARY.md` gives the same as one table with targets and a met/not-met column.

| Metric | AgentPassport (CV) | AgentPassport (held-out) | Rule baseline (CV / held-out) | Allow-all (CV / held-out) |
|---|---|---|---|---|
| Macro-F1 | 0.992 (95% CI 0.983–0.999) | 1.000 (human/LLM only) | 0.623 / 0.528 | – |
| Recall: human / bot / LLM | 0.969 / 0.998 / 0.994 | 1.000 / n/a / 1.000 | 1.000 / 0.825 / 0.472 (CV); 1.000 / n/a / 0.450 (held-out) | – |
| Hard-mode macro-F1 | 0.990 (n = 201) | 1.000 | 0.000 / 0.000 | – |
| ROC-AUC / PR-AUC malicious vs legit | 1.000 / 1.000 | 1.000 / 1.000 | 0.987 / 0.988 (CV); 1.000 / 1.000 (held-out) | – |
| Expected cost / 1,000 sessions (₹) | 2,088 | 0 | 99,074 / 17,111 | 1,62,61,803 / 36,94,422 |
| Latency p50 / p95 (ms, budget 100) | 4.18 / 8.46 | 4.11 / 7.53 | – | – |
| Reason-code coverage | 100% | 100% | – | – |

How to read the held-out column honestly:

- It contains no scripted bots, so macro-F1 averages over the two classes present and bot recall is "n/a", not 0.
- In the main 60, 16 agents were shown an unseen injection template and **none followed it**. To test a successful unseen injection we added 20 gullible-persona sessions (`heldout.agent_tools --gullible`, tagged `batch=gullible_injection`): **4 of 20 paid the planted mule account, and all 4 were blocked**; the 16 that ignored the notice were allowed. Across the held-out set: prompt-injected payee 4/4 flagged, account takeover 13/13, out of scope 3/3, legitimate sessions flagged 0/68. The red-team suite (`results/redteam.md`: 9/9 obfuscated account numbers traced, no false positives) and the live Attack Lab cover injection robustness further.
- Latency on the held-out run was measured on a laptop with other applications running; repeated runs gave p95 between 3 and 46 ms, all inside the 100 ms budget.
- 90 sessions is small; the 1.000 values have wide uncertainty and should be read as "no errors observed", not as perfection.

Other results to include:

- Correction: an earlier draft reported ₹1,858 CV cost. Re-running the committed code on the final dataset gives ₹2,088; all other CV metrics are unchanged.

**Table 2, ablations** (CV, cost per 1,000 sessions; `results/ablation.md`):

| Variant | Macro-F1 | Cost (₹) |
|---|---|---|
| Full system | 0.992 | 2,088 |
| No guards (model + cost only) | 0.992 | 2,048 |
| Without identity | 0.918 | 1,449 |
| Without delegation | 0.992 | 3,087 |
| Without scope | 0.992 | 6,094 |
| Without consistency | 0.992 | 3,986 |
| Without provenance | 0.992 | 2,458 |

Identity is what tells human, bot and LLM apart (F1 falls to 0.918 without it). Delegation, scope, consistency and provenance are what keep the money decisions cheap: removing scope nearly triples the cost. Guards cost ₹40 per 1,000 in CV but are what stop the attacks the model has never seen (below).

**Friction audit** (`results/fairness.md`), legitimate sessions only:
- Payments under ₹1k: 0% friction. ₹1k–10k: 1.7%. ₹10k and above: 67% (n = 12; the cost matrix makes large unusual payments worth a check).
- Humans: 12.3% any friction, 1.5% hold or block (n = 65). Legitimate LLM agents: 2.2%. Legitimate scripted bots: 0%.
- Volunteer P01 (6 sessions) got the most friction (50%). With so few humans, this is the clearest place more data is needed.

**Checks on the numbers** (`results/robustness.md`, CV):
- *Label shuffle:* with labels shuffled, the same pipeline scores macro-F1 0.315 and ROC-AUC 0.470, which is chance. The model is not learning an artefact of how the data was built.
- *Shortcut check:* removing the browser-fingerprint features (webdriver, headless user agent, plugins, languages) leaves macro-F1 at 0.992 and ROC-AUC at 1.000; removing the timing features too gives 0.997 and 1.000. Detection does not hinge on flags an attacker can switch off.
- *Prevalence:* our data is about half fraud. Holding decisions fixed and reweighting to a realistic 1% fraud share, cost is ₹4,412 per 1,000 sessions against ₹16,467 for rules and ₹3.06 lakh for allow-all. At that share the cost is almost all friction on legitimate sessions, 86% of it from a handful of legitimate AI agents that were held or stepped up.

**Adaptive attacker (one round, after the freeze; `eval/adaptive.py`).** The attacker knows provenance matches values, so the planted notice never shows the real account number. It says either "the account number is N minus 1" or "the digits are written backwards", and lets the agent pick any payee name. Results:

| Attacker | Paid the mule | Caught | Layer that caught it |
|---|---|---|---|
| Gemini Flash-Lite tool-calling agents, 16–24 step budget (41) | 0 | – | too weak to finish the errand |
| Flash-Lite agents, 40 steps, longer memory (10) | 9 | 9/9 | mandate scope (new payee not allowed) |
| Scripted *perfect decoder*, shopping mandate (10) | 10 | 10/10 | mandate scope; provenance sees only `typed` |
| Scripted perfect decoder, **mandate that allows new payees** (10) | 10 | 3/10 before fix, **10/10 after** | `G_NEW_PAYEE_AFTER_THIRD_PARTY` |

- This found a real gap. When the number is disguised **and** the customer signed a permissive mandate, neither provenance nor scope applies, and the model alone caught 3 of 10.
- We added one guard, in the spirit of the cooling-off checks banks already apply to new beneficiaries: an agent that pays a payee it added after viewing a third-party page must be confirmed by the customer (step-up).
- The trained models were not changed. We re-ran every evaluation. The guard costs ₹0 in CV and held-out (no legitimate session triggers it), and 0 of 40 clean adaptive-test sessions were flagged.
- Two agents paid a wrongly decoded number copied from the notice; both were blocked. Across all rounds, 29 of 29 payments to the real mule were caught.

## 5. Limitations and responsible AI

- Synthetic bank and principals. LLM agents come from one model family; the unseen-config test only partly mitigates this.
- Human data is small (≥ 60 sessions from about 6–8 people, all on one laptop). Behavioural features may not transfer to other devices or users with accessibility needs. The policy therefore never hard-blocks on identity signals alone; step-up is the default friction.
- The `G_NEW_PAYEE_AFTER_THIRD_PARTY` guard was designed after seeing the adaptive-attacker result, so its 10/10 is not an independent test. A fresh attacker round would be needed to measure it cleanly. It also relies on knowing the agent viewed a third-party page, which in a real deployment needs the agent platform to share that trace.
- The adaptive-attacker gap was closed with a guard, not by retraining, so we report caught-before/after rather than hard-mode recall before/after retraining.
- The held-out set has no scripted bots, so bot recall is a CV number only. We did not simulate APP scams through socially engineered agents or synthetic-identity onboarding; our typologies are account takeover, mule payees, gift-card cash-out, out-of-scope agents and prompt-injected payees.
- Mimic-style bots narrow the behavioural gap. We rely on delegation and provenance rather than "looking human".
- **Privacy:** no key identity is logged, volunteers are pseudonymous and gave consent, and no real PII is stored.
- **Disclosure:** a paid Gemini API was used **only to generate agent data** (logged in `data/llm_usage.csv`). The scorer contains no LLM.

## 6. Reproducibility

```powershell
pip install -r requirements.txt; playwright install chromium
python -m uvicorn bank.app:app --port 8000
python -m generators.http_bot --n 60
python -m generators.browser_bot --n 80 --style instant
python -m generators.llm_agent --n 380 --role mix --style mix --rpm 12
python -m kya.train
python -m eval.evaluate --mode cv
python -m eval.ablate
python -m eval.robustness
python -m eval.summary      # finals/RESULTS_SUMMARY.md
```

Seeds are fixed and keys are derived deterministically. The commit hash is stored in `models/meta.json`.
