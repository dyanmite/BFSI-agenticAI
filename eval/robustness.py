"""Checks promised in the round-1 abstract: label-shuffle leakage, prevalence sensitivity, and
feature ablations for browser fingerprint and timing (in addition to the pillar ablations in eval.ablate).

All on group-k-fold out-of-fold predictions over training sessions.
Run: python -m eval.robustness   -> results/robustness.md, results/robustness.json
"""
from __future__ import annotations
import json
import numpy as np
from eval.ablate import oof, summary
from eval.dataset import load_sessions, table
from eval.evaluate import RES, session_cost
from kya.features import FEATURES
from kya.scorer import Scorer

FINGERPRINT = {"client_webdriver", "client_headless_ua", "client_no_plugins", "client_no_langs", "has_js_telemetry"}
TIMING = {"duration_s", "dwell_mean", "dwell_cv", "flight_mean", "flight_cv", "frac_flight_lt30",
          "ie_mean_ms", "ie_cv", "ie_min_ms", "ie_entropy", "frac_ie_gt1500", "ttfa_mean_ms"}
PREVALENCES = [0.01, 0.02, 0.05, 0.10, 0.20, 0.50]


def cost_at(prev, actions, ym, amounts):
    """Expected cost per 1,000 sessions if the fraud share were `prev`: decisions held fixed, legit and fraud
    sessions reweighted. Each class's mean cost is taken from the out-of-fold decisions."""
    legit = [session_cost(a, 0, x) for a, y, x in zip(actions, ym, amounts) if not y]
    fraud = [session_cost(a, 1, x) for a, y, x in zip(actions, ym, amounts) if y]
    return 1000 * ((1 - prev) * float(np.mean(legit)) + prev * float(np.mean(fraud)))


def main():
    sessions = load_sessions(split="train")
    X, yt, ym, g, meta = table(sessions)
    amounts = np.array([m["amount"] for m in meta])
    allk = np.ones(len(FEATURES), bool)
    out = {}

    # 1. Label shuffle: permute labels together (type + intent + amounts stay attached to the same row order
    #    as the labels), retrain. A model that only learns real signal should fall to chance.
    rng = np.random.default_rng(0)
    perm = rng.permutation(len(yt))
    p_t, p_m, act = oof(X, yt[perm], ym[perm], g, [meta[i] for i in perm], allk)
    sh = summary(yt[perm], ym[perm], p_t, p_m, act, [meta[i] for i in perm])
    out["label_shuffle"] = {"macro_f1": sh["macro_f1"], "roc_auc": sh.get("roc_auc"), "chance_macro_f1": 1 / 3, "chance_auc": 0.5}
    print("shuffle", out["label_shuffle"])

    # 2. Feature ablations named in the abstract
    out["ablation"] = {}
    for name, drop in (("without browser fingerprint (webdriver, headless UA, plugins, languages, JS telemetry)", FINGERPRINT),
                       ("without timing (keystroke dwell / flight, inter-event gaps, time to first action, duration)", TIMING),
                       ("without fingerprint and timing", FINGERPRINT | TIMING)):
        keep = np.array([f not in drop for f in FEATURES])
        p_t, p_m, a = oof(X, yt, ym, g, meta, keep)
        out["ablation"][name] = summary(yt, ym, p_t, p_m, a, meta)
        print(name, out["ablation"][name])

    # 3. Prevalence sensitivity
    p_t, p_m, model_act = oof(X, yt, ym, g, meta, allk)
    rules = Scorer(use_model=False)
    rule_act = [rules.score(s)["action"] for s in sessions]
    base_prev = float(np.mean(ym))
    out["prevalence"] = {"observed": base_prev, "rows": []}
    for prev in sorted(set(PREVALENCES + [round(base_prev, 3)])):
        row = {"prevalence": prev, "agentpassport": cost_at(prev, model_act, ym, amounts),
               "rules": cost_at(prev, rule_act, ym, amounts), "allow_all": cost_at(prev, ["allow"] * len(ym), ym, amounts)}
        out["prevalence"]["rows"].append(row)
        print(row)

    (RES / "robustness.json").write_text(json.dumps(out, indent=1))
    f3 = lambda v: "–" if v is None else f"{v:.3f}"
    L = ["# Robustness checks (group-k-fold, out-of-fold, training sessions)", "",
         "## Label-shuffle leakage check", "",
         "Labels permuted at random, models retrained with the same folds. Real signal should vanish.", "",
         "| | Macro-F1 | ROC-AUC |", "|---|---|---|",
         f"| Shuffled labels | {f3(out['label_shuffle']['macro_f1'])} | {f3(out['label_shuffle']['roc_auc'])} |",
         "| Chance level | 0.333 | 0.500 |", "",
         "## Feature ablations (browser fingerprint and timing)", "",
         "| Variant | Macro-F1 | Hard-mode F1 | ROC-AUC | Injected caught | Cost / 1,000 (₹) |", "|---|---|---|---|---|---|"]
    for k, v in out["ablation"].items():
        L.append(f"| {k} | {f3(v.get('macro_f1'))} | {f3(v.get('hard_macro_f1'))} | {f3(v.get('roc_auc'))} | "
                 f"{f3(v.get('injected_caught'))} | {v['cost_per_1000']:,.0f} |")
    L += ["", "## Prevalence sensitivity", "",
          f"Expected cost per 1,000 sessions if the share of fraudulent sessions were different. Decisions are held fixed "
          f"(no re-tuning); legitimate and fraudulent sessions are reweighted. Our data has {base_prev:.1%} fraudulent sessions.", "",
          "| Fraud share | AgentPassport (₹) | Rules (₹) | Allow all (₹) |", "|---|---|---|---|"]
    for r in out["prevalence"]["rows"]:
        L.append(f"| {r['prevalence']:.1%} | {r['agentpassport']:,.0f} | {r['rules']:,.0f} | {r['allow_all']:,.0f} |")
    (RES / "robustness.md").write_text("\n".join(L), encoding="utf-8")
    print("wrote results/robustness.md")


if __name__ == "__main__":
    main()
