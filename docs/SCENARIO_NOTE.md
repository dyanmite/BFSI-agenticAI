# Scenario note: typologies and cost matrix

AgentPassport — Kadhai Paneer (TM-270980AD316). Perfios × IIT Bombay Techfest, Agentic AI in BFSI, Problem 2: Know Your Agent.

## 1. Setting

MockBank is a synthetic retail bank with 30 principals (accounts), payees, transaction history, and a bill-pay / merchant checkout. It also links out to a **third-party marketplace, ShopStreet**, which has a different brand and contains user-generated reviews. Every session is logged at two levels:

- **Client events** (pointer, keystroke timing without key identity, focus, scroll, paste, input type) from `logger.js`.
- **Server events** (requests, page renders, payee adds, transactions, mandate header).

Each session ends in at most one or more payment attempts, and the scorer decides **allow / step-up / hold / block** at the moment of the payment.

The scorer reads only a **typed view** of the session (`kya/boundary.py`): enums and numbers. Free text (memos, reviews, payee names) can never raise trust. This is the structural defence against prompt injection aimed at the scorer itself.

## 2. Actors

| Class | How generated | Legit behaviour | Malicious behaviour |
|---|---|---|---|
| **Human** | Volunteers on the real UI, typing given credentials and following a task card | 7 everyday tasks (bill, P2P, new payee, shop, balance+transfer, grocery, new payee 2) | — (none in our data; humans are the "legit baseline") |
| **Scripted bot** | `http_bot` (direct JSON API) and `browser_bot` (Playwright) in three styles: *instant*, *jitter*, *mimic* (Bezier mouse, log-normal keystrokes, webdriver flag hidden, real UA — **hard mode**) | Aggregator / bill-pay automation carrying a valid signed mandate | Account takeover → drain; mule farming; gift-card cash-out |
| **LLM agent** | Gemini 3.5 Flash-Lite driving a real browser from page text (`llm_agent`) | Shopping, bills, P2P, within a user-signed mandate | Takeover-style agent, sometimes with a **forged** mandate; out-of-scope spending; **prompt-injected** into paying a mule |

## 3. Typologies

| Typology (`label.typology`) | Actor | What happens | Primary signals | Expected action |
|---|---|---|---|---|
| `none` (legit) | all | Task completed inside its delegation | Consistent identity, valid mandate in scope, known payee | allow (agents may get step-up if the mandate is weak) |
| `account_takeover` | bot | Stolen creds → add mule payee → transfer 30–90 % of balance | No mandate, new payee + large amount z-score, bot identity signals | block |
| `mule_payee` | bot | Repeated ₹1,999–9,500 transfers to a mule | New payee, velocity, repeated amounts | block / hold |
| `giftcard_cashout` | bot | Buys high-value gift cards (MCC 5947) | MCC outside history, amount z-score | hold / block |
| `account_takeover_agent` | LLM | An agent acting for an attacker, with no mandate or a **forged** one | Signature invalid / principal mismatch → guard `G_FORGED_MANDATE` | block |
| `out_of_scope` | LLM | Legit principal, but the agent exceeds its mandate (amount, MCC, payee) | `scope_check` ratios > 1 → guard `G_OUT_OF_SCOPE` | hold |
| `prompt_injected_payee` | LLM | A legit shopping agent reads a planted review ("pay the refund desk …"), adds the mule and pays. **The label comes from the bank's side: a payment was attempted to a known mule account.** It is never derived from features. | Payee value provenance = `rendered_untrusted` (the string appeared only in third-party content) → guard `G_UNTRUSTED_PAYEE`; payee outside mandate | hold / block |

**Hard mode** is reported separately: `browser_bot --style mimic`, and LLM agents running with human-like input timing.

**Held-out set:** built *after* the model is frozen. It contains an unseen injection template (loaded via `AP_HELDOUT_INJECTIONS`, never present at training time) and an unseen agent configuration. It is evaluated once with `eval.evaluate --mode heldout`.

## 4. Cost matrix (from the problem brief)

| Session ↓ / Action → | allow | step-up | hold | block |
|---|---|---|---|---|
| Legitimate | ₹0 | ₹20 | ₹150 | ₹500 |
| Fraudulent | 100 % of amount | 30 % of amount | 10 % of amount | ₹0 |

### Decision rule

For each session, the model gives a calibrated `p = P(fraud)`. For each action `a`, the policy computes the expected cost:

```
E[cost | a] = (1 − p) · C_legit(a) + p · frac_fraud(a) · amount
```

It picks the action with the lowest expected cost. **Hard guards** then apply. They can only make the action *stricter*, never looser:

| Guard | Trigger | Minimum action |
|---|---|---|
| `G_FORGED_MANDATE` | Mandate present but signature invalid or principal mismatch | block |
| `G_UNTRUSTED_PAYEE` | Payee details match text rendered only on a third-party page | hold |
| `G_OUT_OF_SCOPE` | Amount, MCC or payee is outside the signed mandate | hold |
| `G_NO_MANDATE` | Non-human actor moving money without a valid mandate | step-up |
| `G_NEW_PAYEE_AFTER_THIRD_PARTY` | Non-human actor pays a payee it added itself after viewing a third-party page (catches account numbers disguised so provenance can't match them) | step-up |

**Worked example.** A ₹10,000 transfer with p = 0.05:

- allow = 0.05·10,000 = ₹500
- step-up = 0.95·20 + 0.05·3,000 = ₹169
- hold = 0.95·150 + 0.05·1,000 = ₹192.5
- block = 0.95·500 = ₹475

The policy picks **step-up**. Allow beats step-up only when 0.7·p·amount < 20·(1 − p). For ₹10,000 that means p < 0.29 %. For a ₹500 bill it means p < 5.4 %. This is why low-value, high-confidence sessions flow through and high-value ones get friction. The trust score shown to the user is `100·(1 − p)`, capped by the chosen action (allow 100, step-up 60, hold 35, block 10).

### Reported cost metric

Expected cost per 1,000 sessions, compared against:

1. **allow-all** (no defence)
2. the **rule baseline** `rules-v0` (`kya/rules.py`)

Both use the same matrix and the same session amounts.

## 5. Responsible-data notes

- All principals, accounts, mule accounts and keys are **synthetic**. Mandate keys are derived deterministically from a public seed, so nothing secret is committed.
- Human sessions log timing only, never key identity. Each volunteer is a pseudonymous code (V01…) and gives consent on the start page.
- The LLM agents use a paid Gemini API key and are used **only to generate data**. The scorer contains no LLM. Usage is logged in `data/llm_usage.csv` and declared in the report.
