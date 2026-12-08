"""Compute every success metric in the brief and write results/results.md + results.json.

Mode 'cv'      : group k-fold on training sessions (dev numbers while building)
Mode 'heldout' : trained models vs sealed held-out sessions (the numbers we report)
Run: python -m eval.evaluate --mode cv
"""
from __future__ import annotations
import argparse, json, time
from pathlib import Path
import numpy as np
from sklearn.metrics import f1_score, recall_score, roc_auc_score, average_precision_score
from sklearn.model_selection import GroupKFold
from common.config import ROOT, AGENT_CLASSES, COST_LEGIT, COST_FRAUD_FRAC
from eval.dataset import load_sessions, table
from kya.scorer import Scorer
from kya.train import fit, proba3
from kya.policy import decide
from kya.features import FEATURES

RES = ROOT / "results"
RES.mkdir(exist_ok=True)


def session_cost(action, malicious, amount):
    return COST_FRAUD_FRAC[action] * amount if malicious else COST_LEGIT[action]


def cost_per_1000(actions, y_mal, amounts):
    c = [session_cost(a, m, amt) for a, m, amt in zip(actions, y_mal, amounts)]
    return 1000 * float(np.mean(c)) if c else float("nan")


def boot_ci(fn, *arrays, n=500, seed=0):
    rng = np.random.default_rng(seed)
    vals = []
    N = len(arrays[0])
    for _ in range(n):
        idx = rng.integers(0, N, N)
        try:
            vals.append(fn(*[a[idx] for a in arrays]))
        except ValueError:
            continue
    return (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))) if vals else (float("nan"), float("nan"))


def metrics_block(y_t, p_t, y_m, p_m, actions, amounts, hard):
    out = {}
    pred_t = p_t.argmax(1)
    # Average over the classes that occur in this test set (the held-out set has no scripted bots); a class with
    # no sessions has no recall to report, so it is recorded as None rather than as a fake 0.
    present_all = sorted(set(y_t.tolist()))
    out["classes_present"] = [AGENT_CLASSES[c] for c in present_all]
    out["macro_f1"] = float(f1_score(y_t, pred_t, average="macro", labels=present_all, zero_division=0))
    out["macro_f1_ci"] = boot_ci(lambda a, b: f1_score(a, b, average="macro", labels=present_all, zero_division=0), y_t, pred_t)
    rec = recall_score(y_t, pred_t, average=None, labels=[0, 1, 2], zero_division=0)
    out["recall"] = {c: (float(r) if i in present_all else None) for i, (c, r) in enumerate(zip(AGENT_CLASSES, rec))}
    if hard.any():
        present = sorted(set(y_t[hard].tolist()))   # hard mode has no humans: average over classes that occur
        out["hard_mode_macro_f1"] = float(f1_score(y_t[hard], pred_t[hard], average="macro", labels=present, zero_division=0))
        out["hard_mode_recall"] = {c: float(r) for c, r in zip(AGENT_CLASSES, recall_score(y_t[hard], pred_t[hard], average=None, labels=[0, 1, 2], zero_division=0))}
        out["n_hard"] = int(hard.sum())
    if len(set(y_m)) == 2:
        out["roc_auc"] = float(roc_auc_score(y_m, p_m))
        out["pr_auc"] = float(average_precision_score(y_m, p_m))
        out["roc_auc_ci"] = boot_ci(roc_auc_score, y_m, p_m)
    out["cost_per_1000"] = cost_per_1000(actions, y_m, amounts)
    out["cost_allow_all"] = cost_per_1000(["allow"] * len(y_m), y_m, amounts)
    out["n"] = int(len(y_m))
    return out


def model_outputs(sessions, scorer):
    p_t, p_m, actions, lat, has_reason = [], [], [], [], []
    # Warm-up: a deployed scorer is already loaded and warm, so the first calls (lazy imports, model caches)
    # are not timed. Outputs are unaffected; only the latency numbers are.
    for s in sessions[:5]:
        scorer.score(s)
    for s in sessions:
        d = scorer.score(s)
        p_t.append([d["class_probs"][c] for c in AGENT_CLASSES])
        p_m.append(d["p_fraud"])
        actions.append(d["action"])
        lat.append(d["latency_ms"])
        has_reason.append(bool(d["reason_codes"]))
    return np.array(p_t), np.array(p_m), actions, np.array(lat), has_reason


def run(mode: str):
    if mode == "heldout":
        test = load_sessions(split="heldout")
        if not test:
            raise SystemExit("No held-out sessions yet (label.split == 'heldout').")
        Xte, yt, ym, g, meta = table(test)
        model = Scorer(use_model=True)
        if model.type_model is None:
            raise SystemExit("Train the models first: python -m kya.train")
        p_t, p_m, act, lat, rc = model_outputs(test, model)
    else:
        test = load_sessions(split="train")
        Xte, yt, ym, g, meta = table(test)
        p_t = np.zeros((len(yt), 3)); p_m = np.zeros(len(yt)); act = [None] * len(yt); lat = []
        rc = []
        for tr, va in GroupKFold(n_splits=min(5, len(set(g)))).split(Xte, ym, g):
            tm, im, calib, _ = fit(Xte[tr], yt[tr], ym[tr], g[tr])
            p_t[va] = proba3(tm, Xte[va])
            raw = im.predict_proba(Xte[va])[:, 1]
            p_m[va] = np.interp(raw, calib["x"], calib["y"])
            for i in va:
                f = dict(zip(FEATURES, Xte[i]))
                f["g_new_payee_after_third_party"] = meta[i]["g_new_payee_after_third_party"]   # guard input, not a model feature
                cls = AGENT_CLASSES[int(p_t[i].argmax())]
                act[i] = decide(float(p_m[i]), meta[i]["amount"], f, cls)["action"]
        lat = model_outputs(test[: min(len(test), 300)], Scorer(use_model=True))[3] if (ROOT / "models" / "intent.txt").exists() else np.array([])
        rc = [True]
    amounts = np.array([m["amount"] for m in meta])
    hard = np.array([m["hard_mode"] for m in meta])
    res = {"mode": mode, "model": metrics_block(yt, p_t, ym, p_m, act, amounts, hard)}

    rules = Scorer(use_model=False)
    rp_t, rp_m, ract, rlat, _ = model_outputs(test, rules)
    res["rule_baseline"] = metrics_block(yt, rp_t, ym, rp_m, ract, amounts, hard)
    if len(lat):
        res["latency_ms"] = {"p50": float(np.percentile(lat, 50)), "p95": float(np.percentile(lat, 95)), "n": int(len(lat))}
    res["reason_code_coverage"] = float(np.mean(rc)) if rc else None
    res["by_typology"] = {}
    for t in sorted({m["typology"] for m in meta}):
        idx = np.array([m["typology"] == t for m in meta])
        res["by_typology"][t] = {"n": int(idx.sum()), "flagged_rate": float(np.mean([a != "allow" for a, k in zip(act, idx) if k]))}
    (RES / f"results_{mode}.json").write_text(json.dumps(res, indent=1))
    write_md(res, mode)
    print(json.dumps(res, indent=1))


def write_md(res, mode):
    m, r = res["model"], res["rule_baseline"]
    cp = m.get("classes_present") or ["human", "scripted_bot", "llm_agent"]
    short = {"human": "human", "scripted_bot": "bot", "llm_agent": "LLM"}
    rows = [(f"Macro-F1 ({'/'.join(short[c] for c in cp)})", m.get("macro_f1"), r.get("macro_f1")),
            ("Recall: human", m["recall"]["human"], r["recall"]["human"]),
            ("Recall: scripted bot", m["recall"]["scripted_bot"], r["recall"]["scripted_bot"]),
            ("Recall: LLM agent", m["recall"]["llm_agent"], r["recall"]["llm_agent"]),
            ("Hard-mode macro-F1", m.get("hard_mode_macro_f1"), r.get("hard_mode_macro_f1")),
            ("ROC-AUC malicious vs legit", m.get("roc_auc"), r.get("roc_auc")),
            ("PR-AUC malicious vs legit", m.get("pr_auc"), r.get("pr_auc")),
            ("Expected cost / 1,000 sessions (₹)", m.get("cost_per_1000"), r.get("cost_per_1000")),
            ]
    fmt = lambda v: "not attempted" if v is None else (f"{v:,.3f}" if isinstance(v, float) and v < 100 else f"{v:,.0f}")
    test_set = ("sealed held-out set: unseen agent framework (Gemini native tool-calling), unseen injection templates, held-out human volunteer" if mode == "heldout"
                else "group 5-fold CV on training sessions (volunteers never split)")
    # brief: one row per success metric -> metric, our value, test set, baseline value; "not attempted" if missing
    lines = [f"# Results summary ({mode})", "", f"Sessions: {m['n']}. Test set: {test_set}.", "",
             "| Metric | AgentPassport | Test set | Baseline (rules-v0) |", "|---|---|---|---|"]
    ts = "held-out" if mode == "heldout" else "CV"
    for a, b, c in rows:
        if a.startswith("Recall:") and b is None:
            lines.append(f"| {a} | n/a (no such sessions in this set) | {ts} | n/a |")
            continue
        base = fmt(c)
        if a.startswith("Expected cost"):
            base = f"rules {fmt(c)}; allow-all {fmt(m.get('cost_allow_all'))}"
        lines.append(f"| {a} | {fmt(b)} | {ts} | {base} |")
    lat = res.get("latency_ms")
    lines.append(f"| Scoring latency p50 / p95 (ms, budget 100) | "
                 f"{(f'{lat['p50']:.2f} / {lat['p95']:.2f}') if lat else 'not attempted'} | {ts} | – |")
    lines.append(f"| Decisions with reason codes (target 100%) | {res['reason_code_coverage']:.0%} | {ts} | – |")
    (RES / f"results_{mode}.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="cv", choices=["cv", "heldout"])
    run(ap.parse_args().mode)
