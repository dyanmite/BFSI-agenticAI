# Session schema

One JSON object per session, saved by the bank to `data/sessions/<session_id>.json`. The brief's
required fields are all present; additions are marked *(added)*.

| Field | Meaning |
|---|---|
| `session_id` | Unique id |
| `principal_id` | Customer the session acts for (`null` before login) |
| `label` | Ground truth written by the generator / bank. **Never read by the scorer.** `agent_class` (human, scripted_bot, llm_agent), `malicious`, `typology`, `generator`, `hard_mode`, `split` (train/heldout), `volunteer` (humans), `paid_mule` (bank ground truth) |
| `mandate.jws` | Attached agent mandate (compact JWS, Ed25519) or null |
| `client` | Device/client attributes: `ua`, `webdriver`, `plugins`, `langs`, `hw`, `viewport`, `tz` |
| `events[]` | Time-ordered events (below) |
| `render_log[]` *(added)* | What the bank displayed: `page`, `source` (bank / third_party), SHA-1 prefixes of the strings shown |
| `decisions[]` *(added)* | Every scoring decision made during the session |

## Event types

| `type` | Fields |
|---|---|
| `page_view` | `page` |
| `pointer` | `kind` (move/down/up), `x`, `y`, `is_trusted` |
| `click` | `target`, `x`, `y`, `is_trusted`, `centroid_dist_px` *(added)* |
| `keystroke` | `field`, `dwell_ms`, `flight_ms`, `is_trusted` (no key identity) |
| `input` | `field`, `input_type`, `len`, `keys_seen` *(added)* |
| `paste`, `focus`, `scroll`, `visibility` | `field` where relevant |
| `form_submit` | `form` |
| `api_call` | `form` (endpoint name) |
| `login` | `ok` |
| `transaction` | `amount`, `payee_id`, `new_payee`, `mcc`, `payee_origin` *(added: principal_history / typed / rendered_untrusted / rendered_bank / unknown)*, `decoy_hit` *(added)*, `hour` |

## Decision (output of `POST /score`)

```json
{"session_id": "s_ab12", "agent_class": "llm_agent",
 "class_probs": {"human": 0.02, "scripted_bot": 0.05, "llm_agent": 0.93},
 "trust_score": 18, "p_fraud": 0.82, "action": "hold",
 "pillars": {"identity": 30, "delegation": 100, "scope": 100, "consistency": 45, "provenance": 0},
 "reason_codes": [{"code": "G_UNTRUSTED_PAYEE", "text": "Payee details originate from untrusted third-party page content", "weight": 1.0, "pillar": "guard"}],
 "expected_costs": {"allow": 14240.0, "step_up": 4275.6, "hold": 1451.4, "block": 90.0},
 "model": "lgbm-20261209-1800", "latency_ms": 2.4}
```

Timestamps: client events use the browser clock (ms), server events the server clock; in this setup
both run on one machine.
