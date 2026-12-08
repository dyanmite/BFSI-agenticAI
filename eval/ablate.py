"""Pillar ablations, a no-guards ablation, and a false-positive (friction) audit.

All numbers are group-k-fold out-of-fold on training sessions (volunteers never split across folds).
Run: python -m eval.ablate            -> results/ablation.md, results/fairness.md, results/ablation.json
"""
from __future__ import annotations
import json
from collections import defaultdict
import numpy as np
from sklearn.metrics import f1_score, roc_auc_score
from sklearn.model_selection import GroupKFold
from common.config import AGENT_CLASSES
from eval.dataset import load_sessions, table
from eval.evaluate import RES, cost_per_1000
from kya.features import FEATURES, FEATURE_GROUPS
from kya.policy import decide, expected_costs
from kya.train import fit, proba3

PILLARS = sorted(set(FEATURE_GROUPS.values()))


def oof(X, yt, ym, g, meta, keep, use_guards=True, seed=0, new_payee_guard=True):
    p_t = np.zeros((len(yt), 3)); p_m = np.zeros(len(yt)); act = [None] * len(yt)
    Xk = np.where(keep, X, 0.0)
    for tr, va in GroupKFold(n_splits=min(5, len(set(g)))).split(Xk, ym, g):
        tm, im, calib, _ = fit(Xk[tr], yt[tr], ym[tr], g[tr], seed=seed)
        p_t[va] = proba3(tm, Xk[va])
        p_m[va] = np.interp(im.predict_proba(Xk[va])[:, 1], calib["x"], calib["y"])
        for i in va:
            f = dict(zip(FEATURES, X[i]))   # policy/guards always see real features; only the model is ablated
            f["g_new_payee_after_third_party"] = meta[i]["g_new_payee_after_third_party"] if new_payee_guard else 0.0
            if use_guards:
                act[i] = decide(float(p_m[i]), meta[i]["amount"], f, AGENT_CLASSES[int(p_t[i].argmax())])["action"]
            else:
                c = expected_costs(float(p_m[i]), meta[i]["amount"])
                act[i] = min(c, key=c.get)
    return p_t, p_m, act


def summary(yt, ym, p_t, p_m, act, meta):
    hard = np.array([m["hard_mode"] for m in meta])
    amounts = np.array([m["amount"] for m in meta])
    pred = p_t.argmax(1)
    out = {"macro_f1": float(f1_score(yt, pred, average="macro", labels=[0, 1, 2], zero_division=0)),
           "cost_per_1000": cost_per_1000(act, ym, amounts)}
    if hard.any():
        out["hard_macro_f1"] = float(f1_score(yt[hard], pred[hard], average="macro", labels=sorted(set(yt[hard].tolist())), zero_division=0))
    if len(set(ym)) == 2:
        out["roc_auc"] = float(roc_auc_score(ym, p_m))
    inj = np.array([m["typology"] == "prompt_injected_payee" for m in meta])
    if inj.any():
        out["injected_caught"] = float(np.mean([a != "allow" for a, k in zip(act, inj) if k]))
    return out


def friction(ym, act, meta):
    """Share of LEGIT sessions that got any friction (not allow), by group."""
    groups = defaultdict(list)
    for m, y, a in zip(meta, ym, act):
        if y:
            continue
        band = "< ₹1k" if m["amount"] < 1000 else "₹1k–10k" if m["amount"] < 10000 else "≥ ₹10k"
        for key in (f"class: {m['agent_class']}", f"amount: {band}", f"hard mode: {m['hard_mode']}"):
            groups[key].append(a)
        if m.get("volunteer"):
            groups[f"volunteer: {m['volunteer']}"].append(a)
    return {k: {"n": len(v), "friction_rate": float(np.mean([a != "allow" for a in v])),
                "hold_or_block_rate": float(np.mean([a in ("hold", "block") for a in v]))} for k, v in sorted(groups.items())}


def main():
    X, yt, ym, g, meta = table(load_sessions(split="train"))
    print(f"{len(X)} sessions")
    allk = np.ones(len(FEATURES), bool)
    runs = {"full": (allk, True, True),
            "full, before the new-payee guard (as frozen)": (allk, True, False),
            "no guards (model + cost only)": (allk, False, False)}
    for p in PILLARS:
        runs[f"without {p}"] = (np.array([FEATURE_GROUPS[f] != p for f in FEATURES]), True, True)
    res, full_act, pre_act = {}, None, None
    for name, (keep, guards, npg) in runs.items():
        p_t, p_m, act = oof(X, yt, ym, g, meta, keep, guards, new_payee_guard=npg)
        res[name] = summary(yt, ym, p_t, p_m, act, meta)
        if name == "full":
            full_act = act
        if name.startswith("full, before"):
            pre_act = act
        print(name, res[name])
    fair = friction(ym, full_act, meta)
    pre = friction(ym, pre_act, meta)
    (RES / "ablation.json").write_text(json.dumps({"ablation": res, "friction": fair}, indent=1))

    f3 = lambda v: "–" if v is None else f"{v:.3f}"
    lines = ["# Ablations (group-k-fold, out-of-fold)", "",
             "| Variant | Macro-F1 | Hard-mode F1 | ROC-AUC | Injected caught | Cost / 1,000 (₹) |", "|---|---|---|---|---|---|"]
    for k, v in res.items():
        lines.append(f"| {k} | {f3(v.get('macro_f1'))} | {f3(v.get('hard_macro_f1'))} | {f3(v.get('roc_auc'))} | "
                     f"{f3(v.get('injected_caught'))} | {v['cost_per_1000']:,.0f} |")
    (RES / "ablation.md").write_text("\n".join(lines), encoding="utf-8")
    lines = ["# Friction on legitimate sessions (full model)", "",
             "| Group | n | Any friction | Hold or block | Any friction before the new-payee guard |", "|---|---|---|---|---|"]
    lines += [f"| {k} | {v['n']} | {v['friction_rate']:.1%} | {v['hold_or_block_rate']:.1%} | {pre[k]['friction_rate']:.1%} |"
              for k, v in fair.items()]
    (RES / "fairness.md").write_text("\n".join(lines), encoding="utf-8")
    print("wrote results/ablation.md and results/fairness.md")


if __name__ == "__main__":
    main()
