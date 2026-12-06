"""Merge a teammate's exported zip of human sessions into data/sessions (run on Jash's laptop).

Run:  .venv\\Scripts\\python -m tools.merge_human_sessions path\\to\\human_sessions_P_....zip [--dry]
Checks every file: valid JSON, human label, valid volunteer code, a safe session id and at least one payment.
Duplicates (same session_id) are skipped, so merging the same zip twice is harmless.
"""
from __future__ import annotations
import argparse, json, re, zipfile
from collections import Counter
from pathlib import Path
from common.config import SESSIONS

CODE_RE = re.compile(r"^[VPKN]\d{2}$")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("zip", type=Path)
    ap.add_argument("--dry", action="store_true", help="check only, copy nothing")
    a = ap.parse_args()
    existing = {f.stem for f in SESSIONS.glob("*.json")}
    added, rejected = Counter(), Counter()
    with zipfile.ZipFile(a.zip) as z:
        for name in z.namelist():
            if not name.endswith(".json") or name.endswith("/"):
                continue
            try:
                s = json.loads(z.read(name).decode("utf-8"))
            except Exception:
                rejected["unreadable json"] += 1
                continue
            lab = s.get("label") or {}
            sid = str(s.get("session_id", ""))
            v = lab.get("volunteer") or ""
            if lab.get("agent_class") != "human":
                rejected["not a human session"] += 1
            elif not CODE_RE.fullmatch(v):
                rejected[f"bad code {v!r}"] += 1
            elif not re.fullmatch(r"s_[0-9a-f]{6,32}", sid):
                rejected["bad session id"] += 1
            elif not any(e.get("type") == "transaction" for e in s.get("events", [])):
                rejected["no payment"] += 1
            elif sid in existing:
                rejected["duplicate (already merged)"] += 1
            else:
                if not a.dry:
                    (SESSIONS / f"{sid}.json").write_text(json.dumps(s), encoding="utf-8")
                existing.add(sid)
                added[v] += 1
    print(f"{'would add' if a.dry else 'added'} {sum(added.values())} sessions from {len(added)} volunteers")
    for v, n in sorted(added.items()):
        print(f"  {v}: {n}")
    for why, n in rejected.items():
        print(f"  rejected {n}: {why}")


if __name__ == "__main__":
    main()
