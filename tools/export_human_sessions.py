"""Pack this laptop's HUMAN volunteer sessions into one zip to send to Jash.

Run:  .venv\\Scripts\\python -m tools.export_human_sessions --letter P
Writes exports/human_sessions_<letter>_<date>.zip and prints a summary. Only human sessions with a
payment and a valid code for your letter are included. Nothing else from your laptop is packed.
"""
from __future__ import annotations
import argparse, json, re, time, zipfile
from collections import Counter
from common.config import ROOT, SESSIONS

CODE_RE = re.compile(r"^[VPKN]\d{2}$")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--letter", required=True, choices=list("VPKN"), help="your organiser letter")
    a = ap.parse_args()
    keep, skipped = [], Counter()
    for f in sorted(SESSIONS.glob("*.json")):
        try:
            s = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            skipped["unreadable"] += 1
            continue
        lab = s.get("label") or {}
        if lab.get("agent_class") != "human":
            continue
        v = lab.get("volunteer") or ""
        if not CODE_RE.fullmatch(v) or v[0] != a.letter:
            skipped[f"code '{v or 'none'}' not {a.letter}xx"] += 1
            continue
        if not any(e.get("type") == "transaction" for e in s.get("events", [])):
            skipped["no payment (task not finished)"] += 1
            continue
        keep.append((f, v))
    out_dir = ROOT / "exports"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / f"human_sessions_{a.letter}_{time.strftime('%Y%m%d_%H%M')}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f, _ in keep:
            z.write(f, f"sessions/{f.name}")
    per = Counter(v for _, v in keep)
    print(f"packed {len(keep)} sessions from {len(per)} volunteers -> {out}")
    for v, n in sorted(per.items()):
        print(f"  {v}: {n}")
    for why, n in skipped.items():
        print(f"  skipped {n}: {why}")
    print("Send that zip file to Jash. Do not send any other file.")


if __name__ == "__main__":
    main()
