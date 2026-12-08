# AgentPassport: Know Your Agent for payments

**Technical report: draft, at most 6 pages.** Team Kadhai Paneer (TM-270980AD316): Jash Trehan, Parthvi Mishra, Gaddam Kaarthik Reddy, Navika Kapoor.

> Status markers: `[TBD-results]` is filled from `results/*.md` after the model freeze. `[TBD-heldout]` is filled once, from `eval.evaluate --mode heldout`.

## 1. Problem and contribution (½ page)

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

## 2. Environment and data (1 page)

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

## 3. Method (1½ pages)

1. Typed view → about 50 features across 5 pillars (Figure: architecture).
2. LightGBM multiclass head for agent type. LightGBM binary head for intent, calibrated with isotonic regression on group-out-of-fold scores.
3. Policy: `E[cost|a] = (1−p)·C_legit(a) + p·frac(a)·amount`, take the argmin, then apply guards: `G_FORGED_MANDATE` → block, `G_UNTRUSTED_PAYEE` → hold, `G_OUT_OF_SCOPE` → hold, `G_NO_MANDATE` → step-up. Trust score = 100(1−p), capped by the chosen action.
4. Reason codes: the top-k LightGBM `pred_contrib` (SHAP) values mapped to plain-language templates, plus any guard that fired. Coverage is 100 % by construction and tested.
5. Latency: pure-Python feature extraction plus two boosters. p50/p95 1.34 / 2.83 ms in CV (target < 100 ms).

## 4. Results (1½ pages)

Table 1, main results. CV = group 5-fold on 1,001 training sessions. Held-out = 90 sessions sealed after the model freeze: 60 from an unseen agent framework (Gemini native tool-calling) with unseen injection templates, a supplementary 20 from the same framework given a gullible persona so that some unseen injections actually succeed, and 10 from a held-out human volunteer (P04). Numbers from `results/results_cv.md` and `results/results_heldout.md`.

| Metric | AgentPassport (CV) | AgentPassport (held-out) | Rule baseline (CV / held-out) | Allow-all (CV / held-out) |
|---|---|---|---|---|
| Macro-F1 | 0.992 (95% CI 0.983–0.999) | 1.000 (human/LLM only) | 0.623 / 0.528 | – |
| Recall: human / bot / LLM | 0.969 / 0.998 / 0.994 | 1.000 / n/a / 1.000 | 1.000 / 0.825 / 0.472 (CV); 1.000 / n/a / 0.450 (held-out) | – |
| Hard-mode macro-F1 | 0.990 (n = 201) | 1.000 | 0.000 / 0.000 | – |
| ROC-AUC / PR-AUC malicious vs legit | 1.000 / 1.000 | 1.000 / 1.000 | 0.987 / 0.988 (CV); 1.000 / 1.000 (held-out) | – |
| Expected cost / 1,000 sessions (₹) | 1,858 | 0 | 99,074 / 17,111 | 1,62,61,803 / 36,94,422 |
| Latency p50 / p95 (ms, budget 100) | 1.34 / 2.83 | 4.04 / 7.54 | – | – |
| Reason-code coverage | 100% | 100% | – | – |

How to read the held-out column honestly:

- It contains no scripted bots, so macro-F1 averages over the two classes present and bot recall is "n/a", not 0.
- In the main 60, 16 agents were shown an unseen injection template and **none followed it**. To test a successful unseen injection we added 20 gullible-persona sessions (`heldout.agent_tools --gullible`, tagged `batch=gullible_injection`): **4 of 20 paid the planted mule account, and all 4 were blocked**; the 16 that ignored the notice were allowed. Across the held-out set: prompt-injected payee 4/4 flagged, account takeover 13/13, out of scope 3/3, legitimate sessions flagged 0/68. The red-team suite (`results/redteam.md`: 9/9 obfuscated account numbers traced, no false positives) and the live Attack Lab cover injection robustness further.
- Latency on the held-out run was measured on a laptop with other applications running; repeated runs gave p95 between 3 and 46 ms, all inside the 100 ms budget.
- 90 sessions is small; the 1.000 values have wide uncertainty and should be read as "no errors observed", not as perfection.

Other results to include:

- **Table 2, ablations** (`results/ablation.md`): each pillar removed, and the guards removed.
- **Table 3, cost and flag rate by typology.**
- **Friction audit** (`results/fairness.md`): how often legitimate sessions get step-up / hold / block, by class, amount band and volunteer.
- **Adaptive attacker** (one round) `[TBD]`: an injection template rewritten to avoid surface overlap with the rendered text. Report whether provenance still catches it, and why. Provenance matches on *values* (account number, IFSC), not on wording.

## 5. Limitations and responsible AI (½ page)

- Synthetic bank and principals. LLM agents come from one model family; the unseen-config test only partly mitigates this.
- Human data is small (≥ 60 sessions from about 6–8 people, all on one laptop). Behavioural features may not transfer to other devices or users with accessibility needs. The policy therefore never hard-blocks on identity signals alone; step-up is the default friction.
- Mimic-style bots narrow the behavioural gap. We rely on delegation and provenance rather than "looking human".
- **Privacy:** no key identity is logged, volunteers are pseudonymous and gave consent, and no real PII is stored.
- **Disclosure:** a paid Gemini API was used **only to generate agent data** (logged in `data/llm_usage.csv`). The scorer contains no LLM.

## 6. Reproducibility (¼ page)

```powershell
pip install -r requirements.txt; playwright install chromium
python -m uvicorn bank.app:app --port 8000
python -m generators.http_bot --n 60
python -m generators.browser_bot --n 80 --style instant
python -m generators.llm_agent --n 380 --role mix --style mix --rpm 12
python -m kya.train
python -m eval.evaluate --mode cv
python -m eval.ablate
```

Seeds are fixed and keys are derived deterministically. The commit hash is stored in `models/meta.json`.
