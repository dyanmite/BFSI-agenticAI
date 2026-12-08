"""Scoring entry point: score(session_json) -> decision.

Uses trained LightGBM heads from models/ when present, otherwise the rule baseline.
Output follows the brief: agent class, Agent Trust Score (0-100), action, ranked reason codes, latency.
"""
from __future__ import annotations
import json, time
from kya.boundary import typed_view
from kya.features import extract, last_amount, FEATURES, FEATURE_GROUPS
from kya import rules
from kya.policy import decide
from common.config import MODELS, AGENT_CLASSES

PILLARS = ["identity", "delegation", "scope", "consistency", "provenance"]


class Scorer:
    def __init__(self, use_model: bool = True):
        self.type_model = self.intent_model = None
        self.meta = {}
        if use_model and (MODELS / "agent_type.txt").exists() and (MODELS / "intent.txt").exists():
            import lightgbm as lgb
            self.type_model = lgb.Booster(model_file=str(MODELS / "agent_type.txt"))
            self.intent_model = lgb.Booster(model_file=str(MODELS / "intent.txt"))
            meta_p = MODELS / "meta.json"
            self.meta = json.loads(meta_p.read_text()) if meta_p.exists() else {}
            self.calib = self.meta.get("calibration")   # isotonic x/y points, optional
        self.name = self.meta.get("version", "lgbm") if self.type_model else "rules-v0"

    # ---- model path -------------------------------------------------------
    def _model_scores(self, f: dict):
        import numpy as np
        x = np.array([[f[k] for k in FEATURES]], dtype=float)
        probs = self.type_model.predict(x)[0]
        cls = AGENT_CLASSES[int(probs.argmax())]
        p = float(self.intent_model.predict(x)[0])
        if self.calib:
            p = float(np.interp(p, self.calib["x"], self.calib["y"]))
        contrib = self.intent_model.predict(x, pred_contrib=True)[0][:-1]
        return cls, dict(zip(AGENT_CLASSES, map(float, probs))), p, dict(zip(FEATURES, contrib))

    def score(self, session: dict) -> dict:
        t0 = time.perf_counter()
        tv = typed_view(session)
        f = extract(tv)
        contrib = None
        if self.type_model:
            cls, probs, p, contrib = self._model_scores(f)
        else:
            cls, probs, r1 = rules.classify(f)
            p, r2 = rules.p_fraud(f, cls)
            reasons = sorted(r1 + r2, key=lambda r: -r[2])
        d = decide(p, last_amount(tv), f, cls)
        if contrib is not None:
            from kya.reasons import explain
            reasons = explain(f, contrib, action=d["action"])
        codes = [{"code": g[0], "text": g[2], "weight": 1.0, "pillar": "guard"} for g in d["guards"]]
        covered = set().union(*[GUARD_COVERS.get(g[0], set()) for g in d["guards"]]) if d["guards"] else set()
        codes += [{"code": c, "text": t, "weight": round(w, 3), "pillar": _pillar_of(c)}
                  for c, t, w in reasons if c not in covered]
        if not codes:
            codes = [{"code": "R_CONSISTENT", "text": "Behaviour and payment consistent with the customer's history", "weight": 0.0, "pillar": "consistency"}]
        return {
            "session_id": session.get("session_id"),
            "agent_class": cls, "class_probs": {k: round(v, 3) for k, v in probs.items()},
            "trust_score": d["trust_score"], "p_fraud": round(p, 4), "action": d["action"],
            "pillars": pillar_scores(f, probs),
            "reason_codes": codes, "expected_costs": d["expected_costs"],
            "model": self.name, "latency_ms": round((time.perf_counter() - t0) * 1000, 3),
        }


# a guard's own reason already says this, so the matching model reason would only repeat it
GUARD_COVERS = {"G_OUT_OF_SCOPE": {"F_SCOPE_OUT_ANY"}, "G_UNTRUSTED_PAYEE": {"F_ORIGIN_UNTRUSTED_ANY", "F_DECOY_HIT_ANY"},
                "G_FORGED_MANDATE": {"F_MANDATE_BAD_SIGNATURE"}, "G_NO_MANDATE": {"F_MANDATE_VALID", "F_MANDATE_PRESENT"}}


def _pillar_of(code: str) -> str:
    m = {"R_NO_TELEMETRY": "identity", "R_WEBDRIVER": "identity", "R_CLICK_NO_MOVE": "identity",
         "R_FILL_NO_KEYS": "identity", "R_LLM_CADENCE": "identity", "R_UNTRUSTED_ORIGIN": "provenance",
         "R_NEW_PAYEE_LARGE": "consistency", "R_GIFTCARD": "consistency", "R_NO_MANDATE": "delegation",
         "R_OUT_OF_SCOPE": "scope", "R_FORGED_MANDATE": "delegation"}
    if code in m:
        return m[code]
    feat = code[2:].lower() if code[:2] in ("F_", "S_") else None
    return FEATURE_GROUPS.get(feat, "other")


def pillar_scores(f: dict, probs: dict | None = None) -> dict:
    """Readable 0-100 sub-scores for the dashboard (display only; never used in a decision).
    identity = how human the session looks, taken from the type model when present.
    scope = None when there is no valid mandate to measure against."""
    human_like = 100 * (1 - min(1, 0.35 * f["client_webdriver"] + 0.25 * f["frac_click_no_move"] +
                                0.25 * f["frac_input_nokeys"] + 0.15 * (1 - f["has_js_telemetry"])))
    if f["mandate_valid"]:
        deleg = 100
    elif f["mandate_bad_signature"]:
        deleg = 0
    else:
        deleg = 50
    if probs and "human" in probs:
        human_like = 100 * probs["human"]
    scope = None if not f["mandate_valid"] else max(0, 100 - 60 * f["scope_out_any"] - 20 * max(0, f["scope_amount_ratio_max"] - 1))
    cons = max(0, 100 - 25 * max(0, f["amount_z_max"] - 1) - 25 * f["new_payee_any"] - 20 * (f["mcc_risk_max"] >= 1))
    prov = 0 if (f["origin_untrusted_any"] or f["decoy_hit_any"]) else (100 if f["origin_history_all"] or not f["txn_count"] else 70)
    return {"identity": round(human_like), "delegation": deleg, "scope": None if scope is None else round(scope),
            "consistency": round(cons), "provenance": prov}


_default = None


def score(session: dict) -> dict:
    global _default
    if _default is None:
        _default = Scorer()
    return _default.score(session)


def reload():
    global _default
    _default = None
