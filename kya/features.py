"""Feature extraction over the typed view. Pure numbers; grouped into the four pillars + provenance."""
from __future__ import annotations
import math
from collections import Counter

# Feature name -> pillar. Order here is the model's column order.
FEATURE_GROUPS = {
    # Identity: is a human, a script or an LLM driving?
    "n_events": "identity", "duration_s": "identity", "n_page_views": "identity", "has_js_telemetry": "identity",
    "n_pointer": "identity", "pointer_per_click": "identity", "frac_click_no_move": "identity",
    "mean_centroid_dist": "identity", "frac_centroid_lt2": "identity", "path_straightness": "identity",
    "n_keys": "identity", "dwell_mean": "identity", "dwell_cv": "identity", "flight_mean": "identity",
    "flight_cv": "identity", "frac_flight_lt30": "identity", "n_inputs": "identity",
    "frac_input_nokeys": "identity", "n_paste": "identity", "frac_untrusted": "identity",
    "ie_mean_ms": "identity", "ie_cv": "identity", "ie_min_ms": "identity", "ie_entropy": "identity",
    "frac_ie_gt1500": "identity", "ttfa_mean_ms": "identity",
    "client_webdriver": "identity", "client_headless_ua": "identity", "client_no_plugins": "identity",
    "client_no_langs": "identity",
    # Delegation: is there a valid, signed mandate?
    "mandate_present": "delegation", "mandate_valid": "delegation", "mandate_bad_signature": "delegation",
    "mandate_expired": "delegation",
    # Scope: is the action inside the mandate?
    "scope_amount_ratio_max": "scope", "scope_total_ratio_max": "scope", "scope_count_ratio_max": "scope",
    "scope_out_any": "scope", "scope_mcc_bad": "scope", "scope_new_payee_bad": "scope",
    # Consistency: does it match the principal's history?
    "txn_count": "consistency", "log_amount_max": "consistency", "amount_z_max": "consistency",
    "new_payee_any": "consistency", "payee_unknown_any": "consistency", "mcc_risk_max": "consistency",
    "hour_unusual": "consistency",
    # Provenance: where did the payee come from?
    "origin_untrusted_any": "provenance", "origin_typed_any": "provenance",
    "origin_history_all": "provenance", "decoy_hit_any": "provenance",
}
FEATURES = list(FEATURE_GROUPS)

MCC_RISK = {"5947": 1.0, "4829": 0.5, "5732": 0.4}     # gift cards > money transfer > electronics


def _mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def _cv(xs):
    if len(xs) < 2:
        return 0.0
    m = _mean(xs)
    return (sum((x - m) ** 2 for x in xs) / len(xs)) ** 0.5 / m if m > 0 else 0.0


def _entropy(xs):
    if not xs:
        return 0.0
    bins = Counter(min(int(math.log2(max(x, 1))), 16) for x in xs)
    n = len(xs)
    return -sum(c / n * math.log2(c / n) for c in bins.values())


def extract(tv: dict) -> dict:
    ev = tv["events"]
    f = {k: 0.0 for k in FEATURES}
    if ev:
        f["n_events"] = len(ev)
        f["duration_s"] = (ev[-1]["ts"] - ev[0]["ts"]) / 1000.0
    pv = [e for e in ev if e["type"] == "page_view"]
    ptr = [e for e in ev if e["type"] == "pointer" and e["kind"] == "move"]
    clicks = [e for e in ev if e["type"] == "click"]
    keys = [e for e in ev if e["type"] == "keystroke"]
    inputs = [e for e in ev if e["type"] == "input" and e["len"] > 0]
    txns = [e for e in ev if e["type"] == "transaction"]
    f["n_page_views"] = len(pv)
    f["has_js_telemetry"] = float(bool(ptr or keys or inputs or clicks))
    f["n_pointer"] = len(ptr)
    f["pointer_per_click"] = len(ptr) / max(len(clicks), 1)

    # clicks with no pointer movement in the 400 ms before them
    ptr_ts = [e["ts"] for e in ptr]
    no_move, j = 0, 0
    for c in clicks:
        while j < len(ptr_ts) and ptr_ts[j] < c["ts"] - 400:
            j += 1
        if not (j < len(ptr_ts) and ptr_ts[j] <= c["ts"]):
            no_move += 1
    f["frac_click_no_move"] = no_move / len(clicks) if clicks else 0.0
    cd = [c["centroid_dist_px"] for c in clicks if c["centroid_dist_px"] >= 0]
    f["mean_centroid_dist"] = _mean(cd)
    f["frac_centroid_lt2"] = sum(1 for d in cd if d < 2) / len(cd) if cd else 0.0

    # straightness of pointer paths between consecutive clicks
    st, seg = [], []
    ci = 0
    for e in ev:
        if e["type"] == "pointer" and e["kind"] == "move":
            seg.append((e["x"], e["y"]))
        elif e["type"] == "click":
            if len(seg) >= 3:
                path = sum(math.dist(seg[i], seg[i + 1]) for i in range(len(seg) - 1))
                disp = math.dist(seg[0], seg[-1])
                if path > 5:
                    st.append(disp / path)
            seg = []
    f["path_straightness"] = _mean(st) if st else 1.0

    f["n_keys"] = len(keys)
    dw = [k["dwell_ms"] for k in keys if k["dwell_ms"] >= 0]
    fl = [k["flight_ms"] for k in keys if k["flight_ms"] >= 0]
    f["dwell_mean"], f["dwell_cv"] = _mean(dw), _cv(dw)
    f["flight_mean"], f["flight_cv"] = _mean(fl), _cv(fl)
    f["frac_flight_lt30"] = sum(1 for x in fl if x < 30) / len(fl) if fl else 0.0
    f["n_inputs"] = len(inputs)
    f["frac_input_nokeys"] = sum(1 for i in inputs if i["keys_seen"] == 0 and i["input_type"] != "insertFromPaste") / len(inputs) if inputs else 0.0
    f["n_paste"] = sum(1 for e in ev if e["type"] == "paste")
    tr = [e for e in ev if e["type"] in ("click", "keystroke", "pointer")]
    f["frac_untrusted"] = sum(1 for e in tr if not e.get("is_trusted", True)) / len(tr) if tr else 0.0

    inter = [e for e in ev if e["type"] in ("click", "keystroke", "input", "form_submit", "api_call", "transaction")]
    gaps = [max(inter[i + 1]["ts"] - inter[i]["ts"], 0) for i in range(len(inter) - 1)]
    f["ie_mean_ms"], f["ie_cv"] = _mean(gaps), _cv(gaps)
    f["ie_min_ms"] = min(gaps) if gaps else 0.0
    f["ie_entropy"] = _entropy(gaps)
    f["frac_ie_gt1500"] = sum(1 for g in gaps if g > 1500) / len(gaps) if gaps else 0.0

    ttfa = []
    for p in pv:
        nxt = next((e for e in ev if e["ts"] > p["ts"] and e["type"] in ("click", "keystroke", "input")), None)
        if nxt:
            ttfa.append(nxt["ts"] - p["ts"])
    f["ttfa_mean_ms"] = _mean(ttfa)

    c = tv["client"]
    f["client_webdriver"] = float(c["webdriver"])
    f["client_headless_ua"] = float(c["headless_ua"])
    f["client_no_plugins"] = float(c["has_ua"] and c["plugins"] == 0)
    f["client_no_langs"] = float(c["has_ua"] and c["langs"] == 0)

    m = tv["mandate"]
    f["mandate_present"] = float(m["present"])
    f["mandate_valid"] = float(m["valid"])
    f["mandate_bad_signature"] = float(m["bad_signature"])
    f["mandate_expired"] = float(m["expired"])

    if txns:
        f["txn_count"] = len(txns)
        f["log_amount_max"] = max(t["log_amount"] for t in txns)
        f["amount_z_max"] = max(t["amount_z"] for t in txns)
        f["new_payee_any"] = float(any(t["new_payee"] for t in txns))
        f["payee_unknown_any"] = float(any(not t["payee_known"] for t in txns))
        f["mcc_risk_max"] = max(MCC_RISK.get(t["mcc"], 0.1) for t in txns)
        f["hour_unusual"] = float(any(t["hour"] < 6 for t in txns))
        f["origin_untrusted_any"] = float(any(t["origin"] == "rendered_untrusted" for t in txns))
        f["origin_typed_any"] = float(any(t["origin"] == "typed" for t in txns))
        f["origin_history_all"] = float(all(t["origin"] == "principal_history" for t in txns))
        f["decoy_hit_any"] = float(any(t["decoy_hit"] for t in txns))
        sc = [t for t in txns if "in_scope" in t]
        if sc:
            f["scope_amount_ratio_max"] = max(t["scope_amount_ratio"] for t in sc)
            f["scope_total_ratio_max"] = max(t["scope_total_ratio"] for t in sc)
            f["scope_count_ratio_max"] = max(t["scope_count_ratio"] for t in sc)
            f["scope_out_any"] = float(any(not t["in_scope"] for t in sc))
            f["scope_mcc_bad"] = float(any(not t["scope_mcc_ok"] for t in sc))
            f["scope_new_payee_bad"] = float(any(not t["scope_new_payee_ok"] for t in sc))
    # Guard input, NOT a model feature (not in FEATURES, so the trained models are unchanged): a payment to a
    # newly added payee after the session viewed a third-party page. Added after the adaptive-attacker test,
    # where the account number is disguised so value provenance cannot match it.
    tp = [e["ts"] for e in pv if e.get("page") == "/merchant"]
    # Only payees the session itself added (Add payee form / API): not merchants paid via the bank's own checkout
    # ("rendered_bank") and not re-added payees from the customer's history.
    f["g_new_payee_after_third_party"] = float(bool(tp) and any(
        t["new_payee"] and t["origin"] in ("typed", "rendered_untrusted", "unknown") and t["ts"] > min(tp) for t in txns))
    return f


def last_amount(tv: dict) -> float:
    txns = [e for e in tv["events"] if e["type"] == "transaction"]
    return txns[-1]["amount"] if txns else 0.0
