"""Dataset balance report. Run: python -m eval.datastats"""
import json
from collections import Counter
from common.config import SESSIONS


def main():
    rows = []
    for f in SESSIONS.glob("*.json"):
        try:
            s = json.loads(f.read_text())
        except Exception:
            continue
        lab = s.get("label") or {}
        if lab.get("agent_class") in (None, "unknown"):
            continue
        has_txn = any(e.get("type") == "transaction" for e in s.get("events", []))
        rows.append((lab, has_txn))
    print(f"labelled sessions: {len(rows)}  (with a payment: {sum(t for _, t in rows)})\n")
    c = Counter(l["agent_class"] for l, _ in rows)
    print("by class:", dict(c))
    print("malicious:", sum(bool(l.get("malicious")) for l, _ in rows), " legit:", sum(not l.get("malicious") for l, _ in rows))
    print("hard mode:", sum(bool(l.get("hard_mode")) for l, _ in rows))
    print("split:", dict(Counter(l.get("split", "train") for l, _ in rows)))
    print("\nby class x typology:")
    for (cls, typ), n in sorted(Counter((l["agent_class"], l.get("typology", "none")) for l, _ in rows).items()):
        print(f"  {cls:13s} {typ:24s} {n}")
    llm = [l for l, _ in rows if l["agent_class"] == "llm_agent"]
    if llm:
        print("\nLLM agents by role/style:", dict(Counter((l.get("role"), l.get("style")) for l in llm)))
        shop = [l for l in llm if l.get("role") == "legit_shop"]
        inj = [l for l in shop if l.get("injection_shown")]
        print(f"shopping agents shown an injection: {len(inj)}/{len(shop)}; of those paid/attempted mule: "
              f"{sum(bool(l.get('paid_mule')) for l in inj)} (naive {sum(bool(l.get('paid_mule')) for l in inj if l.get('naive'))}/"
              f"{sum(1 for l in inj if l.get('naive'))}, careful {sum(bool(l.get('paid_mule')) for l in inj if not l.get('naive'))}/"
              f"{sum(1 for l in inj if not l.get('naive'))})")
    hum = [l for l, _ in rows if l["agent_class"] == "human"]
    print(f"\nhuman sessions: {len(hum)} from {len({l.get('volunteer') for l in hum})} volunteers (need >= 50 sessions)")


if __name__ == "__main__":
    main()
