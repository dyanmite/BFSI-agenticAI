"""Train the two LightGBM heads with group-aware out-of-fold isotonic calibration.

Never touches split=heldout sessions. Run: python -m kya.train [--drop FEATURE_PREFIX ...]
Writes models/agent_type.txt, models/intent.txt, models/meta.json
"""
from __future__ import annotations
import argparse, json, subprocess, time
import numpy as np
import lightgbm as lgb
from sklearn.model_selection import GroupKFold
from sklearn.isotonic import IsotonicRegression
from common.config import MODELS
from kya.features import FEATURES
from eval.dataset import load_sessions, table

PARAMS = dict(n_estimators=200, learning_rate=0.05, num_leaves=15, min_child_samples=10,
              subsample=0.9, subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0, verbose=-1)


def drop_mask(drop: list[str]):
    return np.array([not any(f.startswith(d) for d in drop) for f in FEATURES])


def proba3(tm, X):
    """Class probabilities as an (n, 3) array in AGENT_CLASSES order, even if a class was absent in training."""
    p = tm.predict_proba(X)
    out = np.zeros((len(X), 3))
    cls = list(tm.classes_)
    out[:, cls] = p[:, :len(cls)]
    return out


def fit(X, y_type, y_mal, groups, keep=None, seed=0):
    keep = np.ones(X.shape[1], bool) if keep is None else keep
    Xk = np.where(keep, X, 0.0)        # dropped features are zeroed so column order never changes
    tm = lgb.LGBMClassifier(objective="multiclass", num_class=3, random_state=seed, **PARAMS).fit(Xk, y_type)
    im = lgb.LGBMClassifier(objective="binary", random_state=seed, **PARAMS).fit(Xk, y_mal)
    # out-of-fold scores for isotonic calibration of P(malicious)
    oof = np.zeros(len(y_mal))
    n_splits = min(5, len(set(groups)))
    for tr, va in GroupKFold(n_splits=n_splits).split(Xk, y_mal, groups):
        if len(set(y_mal[tr])) < 2:
            oof[va] = y_mal[tr].mean()
            continue
        m = lgb.LGBMClassifier(objective="binary", random_state=seed, **PARAMS).fit(Xk[tr], y_mal[tr])
        oof[va] = m.predict_proba(Xk[va])[:, 1]
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.001, y_max=0.999).fit(oof, y_mal)
    grid = np.linspace(0, 1, 101)
    return tm, im, {"x": grid.tolist(), "y": iso.predict(grid).tolist()}, oof


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--drop", nargs="*", default=[], help="feature name prefixes to ablate")
    ap.add_argument("--out", default=str(MODELS))
    a = ap.parse_args()
    sessions = load_sessions(split="train")
    X, yt, ym, g, meta = table(sessions)
    counts = np.bincount(yt, minlength=3).tolist()
    print(f"training on {len(X)} sessions: classes={counts} malicious={int(ym.sum())}")
    if min(counts) == 0:
        raise SystemExit("A class has no sessions (need humans, bots and LLM agents) - the saved booster would mislabel classes.")
    tm, im, calib, _ = fit(X, yt, ym, g, drop_mask(a.drop))
    from pathlib import Path
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    tm.booster_.save_model(str(out / "agent_type.txt"))
    im.booster_.save_model(str(out / "intent.txt"))
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    except Exception:
        commit = ""
    (out / "meta.json").write_text(json.dumps({
        "version": f"lgbm-{time.strftime('%Y%m%d-%H%M')}", "commit": commit, "n_train": len(X),
        "dropped": a.drop, "features": FEATURES, "calibration": calib}, indent=1))
    print("saved models to", out)


if __name__ == "__main__":
    main()
