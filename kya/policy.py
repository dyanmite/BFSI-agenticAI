"""Decision policy: expected-cost minimisation under the brief's matrix, plus hard guards.

Guards can only make the action MORE severe (and cap trust lower). Nothing in the session can
relax a guard; that is the structural half of the trust boundary.
"""
from __future__ import annotations
from common.config import COST_LEGIT, COST_FRAUD_FRAC, ACTIONS, SEVERITY


def expected_costs(p_fraud: float, amount: float) -> dict:
    p = min(max(p_fraud, 0.0), 1.0)
    return {a: (1 - p) * COST_LEGIT[a] + p * COST_FRAUD_FRAC[a] * amount for a in ACTIONS}


def guards(f: dict, agent_class: str) -> list[tuple[str, str, str]]:
    """Return (guard_code, minimum_action, plain-language reason)."""
    g = []
    if f.get("origin_untrusted_any") or f.get("decoy_hit_any"):
        g.append(("G_UNTRUSTED_PAYEE", "hold", "Payee details originate from untrusted third-party page content"))
    if f.get("mandate_bad_signature"):
        g.append(("G_FORGED_MANDATE", "block", "Agent mandate signature does not verify against the principal's key"))
    if agent_class != "human" and f.get("txn_count", 0) > 0 and not f.get("mandate_valid"):
        g.append(("G_NO_MANDATE", "step_up", "Non-human session moving money without a valid signed mandate"))
    if agent_class != "human" and f.get("g_new_payee_after_third_party"):
        g.append(("G_NEW_PAYEE_AFTER_THIRD_PARTY", "step_up",
                  "Agent is paying a payee it added after reading a third-party page: confirm with the customer"))
    if f.get("mandate_valid") and f.get("scope_out_any"):
        g.append(("G_OUT_OF_SCOPE", "hold", "Payment falls outside the mandate's amount, merchant or payee scope"))
    return g


def decide(p_fraud: float, amount: float, f: dict, agent_class: str) -> dict:
    costs = expected_costs(p_fraud, amount) if f.get("txn_count", 0) > 0 else {"allow": 0.0, "step_up": 20.0, "hold": 150.0, "block": 500.0}
    action = min(costs, key=costs.get)
    g = guards(f, agent_class)
    for _, minimum, _ in g:
        if SEVERITY[minimum] > SEVERITY[action]:
            action = minimum
    trust = round(100 * (1 - p_fraud))
    cap = {"allow": 100, "step_up": 60, "hold": 35, "block": 10}[action]
    trust = min(trust, cap)
    return {"action": action, "trust_score": int(max(0, min(100, trust))),
            "expected_costs": {k: round(v, 2) for k, v in costs.items()}, "guards": g}
