"""Load saved sessions into a feature table with labels and grouping keys."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
from common.config import SESSIONS, AGENT_CLASSES
from kya.boundary import typed_view
from kya.features import extract, FEATURES


# Pre-registered on 2026-12-06, before any volunteer other than V01 existed:
# volunteer codes are <organiser letter><2 digits> (V/P/K/N, one letter per laptop). For every letter with at
# least 4 volunteers, the highest-numbered volunteer is held out entirely (all their sessions -> split heldout).
# So held-out humans are people the model never saw, spread across several laptops.
MIN_VOLUNTEERS_PER_LETTER = 4


def heldout_volunteers(folder: Path = SESSIONS) -> set[str]:
    by_letter: dict[str, set[str]] = {}
    for f in folder.glob("*.json"):
        try:
            lab = json.loads(f.read_text()).get("label") or {}
        except Exception:
            continue
        v = lab.get("volunteer")
        if lab.get("agent_class") == "human" and v and len(v) == 3 and v[1:].isdigit():
            by_letter.setdefault(v[0], set()).add(v)
    return {max(vs, key=lambda x: int(x[1:])) for vs in by_letter.values() if len(vs) >= MIN_VOLUNTEERS_PER_LETTER}


def load_sessions(folder: Path = SESSIONS, split: str | None = None):
    out = []
    held_vols = heldout_volunteers(folder)
    for f in sorted(folder.glob("*.json")):
        try:
            s = json.loads(f.read_text())
        except Exception:
            continue
        lab = s.get("label") or {}
        if lab.get("agent_class") not in AGENT_CLASSES or lab.get("lab"):
            continue                      # Attack Lab sessions are demo-only, never train or test data
        sp = lab.get("split", "train")
        if lab.get("volunteer") in held_vols:
            sp = "heldout"
        if split == "heldout" and sp != "heldout":
            continue
        if split == "train" and sp == "heldout":
            continue
        out.append(s)
    return out


def table(sessions):
    X, y_type, y_mal, groups, meta = [], [], [], [], []
    for s in sessions:
        lab = s["label"]
        tv = typed_view(s)
        f = extract(tv)
        X.append([f[k] for k in FEATURES])
        y_type.append(AGENT_CLASSES.index(lab["agent_class"]))
        # Cost-matrix row: "legitimate (human or authorised agent)" vs "fraudulent or compromised".
        # An agent paying outside its signed mandate is not authorised for that payment -> fraud row.
        # Outcome-based, like paid_mule: only counts if a payment really broke the signed mandate.
        broke_mandate = any(e.get("type") == "transaction" and e.get("in_scope") is False for e in tv["events"])
        y_mal.append(int(bool(lab.get("malicious")) or (bool(lab.get("unauthorised")) and broke_mandate)))
        groups.append(lab.get("volunteer") or s["session_id"])
        txn = [e for e in s["events"] if e.get("type") == "transaction"]
        meta.append({"session_id": s["session_id"], "generator": lab.get("generator", ""), "hard_mode": bool(lab.get("hard_mode")),
                     "typology": ("out_of_scope_stayed_in_scope" if lab.get("unauthorised") and not broke_mandate else lab.get("typology", "none")), "amount": sum(float(e.get("amount", 0)) for e in txn),
                     "agent_class": lab["agent_class"], "volunteer": lab.get("volunteer"),
                     "g_new_payee_after_third_party": f.get("g_new_payee_after_third_party", 0.0)})   # guard input, not a model feature
    return np.array(X, dtype=float), np.array(y_type), np.array(y_mal), np.array(groups), meta
