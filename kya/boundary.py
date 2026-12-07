"""Trust boundary: the ONLY way session data reaches the scorer.

Everything an agent can author (payee names, memos, page text, mandate free text, user-agent prose)
is dropped here. What passes is numbers, booleans and values from fixed enums. Mandate authenticity
is reduced to signature/scope booleans computed from the bank's own key registry and records.
Consequence (tested in tests/test_boundary.py): an attacker can lower trust by leaving evidence,
but cannot raise it by writing persuasive text anywhere.
"""
from __future__ import annotations
import math, re
from functools import lru_cache
from mandate.mandate import verify_mandate, scope_check
from mandate import principals as P

EVENT_TYPES = {"page_view", "pointer", "click", "keystroke", "input", "paste", "focus", "blur", "scroll",
               "visibility", "form_submit", "api_call", "transaction", "login"}
PAGES = {"/login", "/home", "/payees/new", "/transfer", "/merchant", "/pay", "/start", "/done"}
POINTER_KINDS = {"move", "down", "up"}
INPUT_TYPES = {"insertText", "insertFromPaste", "insertReplacementText", "deleteContentBackward",
               "insertFromDrop", "other"}
ORIGINS = {"principal_history", "typed", "rendered_untrusted", "rendered_bank", "unknown"}
FIELDS = {"username", "password", "payee-name", "payee-acct", "payee-ifsc", "amount", "payee-select",
          "merchant-amount", "memo", "volunteer", "other"}
MCC_RE = re.compile(r"^\d{4}$")


def _num(v, default=0.0):
    try:
        f = float(v)
        return f if math.isfinite(f) else default
    except (TypeError, ValueError):
        return default


def _enum(v, allowed, default="other"):
    return v if v in allowed else default


def _page(v):
    v = str(v or "")
    for p in PAGES:
        if v == p or v.startswith(p + "/"):
            return p
    return "other"


@lru_cache(maxsize=1)
def _registry():
    d = P.load()
    return {p["id"]: p for p in d["principals"]}


def typed_view(session: dict) -> dict:
    pid = session.get("principal_id")
    principal = _registry().get(pid)
    known_payees = {p["id"] for p in principal["payees"]} if principal else set()
    hist = principal["history"] if principal else []
    hist_payees = {h["payee_id"] for h in hist}
    hist_amounts = [h["amount"] for h in hist] or [1000]
    logs = [math.log1p(a) for a in hist_amounts]
    mu = sum(logs) / len(logs)
    sd = (sum((x - mu) ** 2 for x in logs) / len(logs)) ** 0.5 or 0.5

    # Mandate validity is judged at the bank's own clock time of the payment (server-recorded transaction
    # events; clients cannot inject those), not at whatever time the session is re-scored later.
    txn_ts = [e.get("ts") for e in session.get("events", []) if e.get("type") == "transaction" and e.get("ts")]
    at = max(txn_ts) / 1000.0 if txn_ts else None
    mc = verify_mandate((session.get("mandate") or {}).get("jws"), pid, now=at)

    c = session.get("client") or {}
    ua = str(c.get("ua") or "")
    client = {
        "webdriver": bool(c.get("webdriver")),
        "headless_ua": "Headless" in ua,             # derived boolean; the UA text itself never passes
        "has_ua": bool(ua),
        "plugins": _num(c.get("plugins"), 0),
        "langs": _num(c.get("langs"), 0),
        "hw": _num(c.get("hw"), 0),
        "vw": _num((c.get("viewport") or [0, 0])[0]), "vh": _num((c.get("viewport") or [0, 0])[1]),
    }

    events, prior_n, prior_total = [], 0, 0.0
    for e in session.get("events") or []:
        t = e.get("type")
        if t not in EVENT_TYPES:
            continue
        o = {"type": t, "ts": _num(e.get("ts"))}
        if t == "page_view":
            o["page"] = _page(e.get("page"))
        elif t == "pointer":
            o.update(kind=_enum(e.get("kind"), POINTER_KINDS, "move"), x=_num(e.get("x")), y=_num(e.get("y")),
                     is_trusted=bool(e.get("is_trusted", True)))
        elif t == "click":
            o.update(x=_num(e.get("x")), y=_num(e.get("y")), is_trusted=bool(e.get("is_trusted", True)),
                     centroid_dist_px=_num(e.get("centroid_dist_px"), -1))
        elif t == "keystroke":
            o.update(dwell_ms=_num(e.get("dwell_ms"), -1), flight_ms=_num(e.get("flight_ms"), -1),
                     is_trusted=bool(e.get("is_trusted", True)), field=_enum(e.get("field"), FIELDS))
        elif t == "input":
            o.update(input_type=_enum(e.get("input_type"), INPUT_TYPES), len=_num(e.get("len")),
                     keys_seen=_num(e.get("keys_seen")), field=_enum(e.get("field"), FIELDS))
        elif t == "paste":
            o["field"] = _enum(e.get("field"), FIELDS)
        elif t == "transaction":
            amount = max(_num(e.get("amount")), 0.0)
            mcc = str(e.get("mcc") or "")
            mcc = mcc if MCC_RE.match(mcc) else "0000"
            payee = str(e.get("payee_id") or "")
            new_payee = bool(e.get("new_payee"))
            o.update(amount=amount, log_amount=math.log1p(amount), amount_z=(math.log1p(amount) - mu) / sd,
                     mcc=mcc, new_payee=new_payee,
                     payee_known=payee in known_payees or payee in hist_payees,
                     payee_in_history=payee in hist_payees,
                     origin=_enum(e.get("payee_origin"), ORIGINS, "unknown"),
                     decoy_hit=bool(e.get("decoy_hit")),
                     hour=_num(e.get("hour"), 12))
            if mc.valid:
                sc = scope_check(mc.payload, amount, mcc, payee, new_payee, prior_n, prior_total)
                o.update(scope_amount_ratio=sc["amount_ratio"], scope_total_ratio=sc["total_ratio"],
                         scope_count_ratio=sc["count_ratio"], scope_mcc_ok=sc["mcc_ok"],
                         scope_payee_ok=sc["payee_ok"], scope_new_payee_ok=sc["new_payee_ok"],
                         in_scope=sc["in_scope"])
            prior_n += 1
            prior_total += amount
        events.append(o)
    events.sort(key=lambda x: x["ts"])
    return {
        "events": events, "client": client,
        "mandate": {"present": mc.present, "valid": mc.valid, "bad_signature": mc.present and not mc.valid_signature,
                    "expired": mc.expired, "principal_match": mc.principal_match},
        "history": {"n": len(hist), "log_mu": mu, "log_sd": sd},
    }
