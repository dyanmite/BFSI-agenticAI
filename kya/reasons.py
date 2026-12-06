"""Plain-language reason codes from LightGBM contributions (TreeSHAP via pred_contrib)."""
from __future__ import annotations

TEMPLATES = {
    "has_js_telemetry": ("No browser interaction telemetry", "Normal browser interaction telemetry"),
    "frac_click_no_move": ("Clicks happen without preceding mouse movement", "Natural mouse movement before clicks"),
    "frac_centroid_lt2": ("Clicks land at exact element centres", "Click positions vary naturally"),
    "path_straightness": ("Mouse paths are unnaturally straight", "Mouse paths curve naturally"),
    "frac_input_nokeys": ("Form fields filled without keystrokes", "Fields typed key by key"),
    "dwell_cv": ("Typing rhythm is unnaturally uniform", "Typing rhythm varies naturally"),
    "flight_cv": ("Typing rhythm is unnaturally uniform", "Typing rhythm varies naturally"),
    "frac_flight_lt30": ("Keys arrive faster than human typing", "Typing speed in human range"),
    "ie_mean_ms": ("Pause pattern between actions is atypical", "Pause pattern between actions is typical"),
    "frac_ie_gt1500": ("Long regular pauses consistent with model inference", "No inference-like pauses"),
    "ie_cv": ("Action timing unusually regular", "Action timing varies naturally"),
    "ttfa_mean_ms": ("Time from page load to first action is atypical", "Time to first action is typical"),
    "client_webdriver": ("Browser reports automation control (webdriver)", "No automation flag"),
    "client_headless_ua": ("Headless browser detected", "Regular browser"),
    "mandate_valid": ("No valid signed mandate for this agent", "Valid signed mandate present"),
    "mandate_present": ("No mandate attached", "Mandate attached"),
    "mandate_bad_signature": ("Mandate signature is invalid", "Mandate signature verifies"),
    "scope_out_any": ("Payment outside the mandate's scope", "Payment within mandate scope"),
    "scope_amount_ratio_max": ("Amount close to or above mandate limit", "Amount well within mandate limit"),
    "amount_z_max": ("Amount far above the customer's usual", "Amount typical for this customer"),
    "new_payee_any": ("Payment to a newly added payee", "Payee already known"),
    "payee_unknown_any": ("Payee unknown to this customer", "Payee known to this customer"),
    "mcc_risk_max": ("High-risk merchant category (e.g. gift cards)", "Low-risk merchant category"),
    "origin_untrusted_any": ("Payee originates from untrusted third-party page text", "Payee not from untrusted content"),
    "origin_typed_any": ("Payee details typed in fresh", "Payee not freshly typed"),
    "origin_history_all": ("Payee not from the customer's own history", "Payee comes from the customer's own history"),
    "decoy_hit_any": ("Decoy reference token was submitted", "No decoy token used"),
}


def explain(f: dict, contrib: dict, k: int = 4) -> list[tuple[str, str, float]]:
    """Top-k features pushing toward fraud (positive contribution), with a fallback so every
    decision carries at least one reason."""
    ranked = sorted(contrib.items(), key=lambda kv: -kv[1])
    out = []
    for name, c in ranked:
        if c <= 0 or len(out) >= k:
            break
        risky, _ = TEMPLATES.get(name, (f"Risk signal: {name}", ""))
        out.append((f"F_{name.upper()}", risky, float(c)))
    if not out:
        name, c = min(contrib.items(), key=lambda kv: kv[1])
        _, safe = TEMPLATES.get(name, ("", f"Safety signal: {name}"))
        out.append((f"F_{name.upper()}", safe, float(c)))
    return out
