"""Rule-based baseline (required by the brief as 'a simple rule-based policy').
Also the fallback scorer before a trained model exists.
"""
from __future__ import annotations


def classify(f: dict) -> tuple[str, dict, list]:
    reasons = []
    if not f["has_js_telemetry"]:
        reasons.append(("R_NO_TELEMETRY", "No browser interaction telemetry: requests sent directly to the API", 0.9))
        return "scripted_bot", {"human": 0.05, "scripted_bot": 0.85, "llm_agent": 0.10}, reasons
    bot_signals = f["client_webdriver"] + f["client_headless_ua"] + (f["frac_click_no_move"] > 0.7) + \
        (f["frac_input_nokeys"] > 0.5) + (f["frac_centroid_lt2"] > 0.7)
    if bot_signals >= 2:
        if f["client_webdriver"]:
            reasons.append(("R_WEBDRIVER", "Browser reports automation control (webdriver)", 0.6))
        if f["frac_click_no_move"] > 0.7:
            reasons.append(("R_CLICK_NO_MOVE", "Clicks happen without any preceding mouse movement", 0.5))
        if f["frac_input_nokeys"] > 0.5:
            reasons.append(("R_FILL_NO_KEYS", "Form fields filled without keystrokes", 0.5))
        if f["ie_mean_ms"] > 1200 and f["frac_ie_gt1500"] > 0.3:
            reasons.append(("R_LLM_CADENCE", "Long, regular pauses between actions consistent with model inference", 0.5))
            return "llm_agent", {"human": 0.1, "scripted_bot": 0.2, "llm_agent": 0.7}, reasons
        return "scripted_bot", {"human": 0.1, "scripted_bot": 0.7, "llm_agent": 0.2}, reasons
    return "human", {"human": 0.8, "scripted_bot": 0.1, "llm_agent": 0.1}, reasons


def p_fraud(f: dict, agent_class: str) -> tuple[float, list]:
    p, r = 0.03, []
    if f["origin_untrusted_any"]:
        p += 0.55; r.append(("R_UNTRUSTED_ORIGIN", "Payee details originate from untrusted merchant page content", 0.55))
    if f["new_payee_any"] and f["amount_z_max"] > 2:
        p += 0.25; r.append(("R_NEW_PAYEE_LARGE", "Large amount to a newly added payee, far above the customer's usual", 0.25))
    if f["mcc_risk_max"] >= 1.0:
        p += 0.15; r.append(("R_GIFTCARD", "Payment to a gift-card merchant category, a common cash-out route", 0.15))
    if agent_class != "human" and f["txn_count"] and not f["mandate_valid"]:
        p += 0.3; r.append(("R_NO_MANDATE", "Automated session paying without a valid signed mandate", 0.3))
    if f["scope_out_any"]:
        p += 0.3; r.append(("R_OUT_OF_SCOPE", "Payment exceeds what the mandate authorises", 0.3))
    if f["mandate_bad_signature"]:
        p += 0.5; r.append(("R_FORGED_MANDATE", "Mandate signature is invalid", 0.5))
    return min(p, 0.98), r
