"""Scripted bots that talk to the JSON API directly (no browser).

Scenarios:
  takeover_drain  - credential-stuffed login, add mule payee, drain                     (malicious)
  mule_farming    - many small transfers to a mule, repeated across principals          (malicious)
  aggregator      - benign balance-check / bill-pay automation with a valid mandate     (legit)
Run: python -m generators.http_bot --n 50
"""
from __future__ import annotations
import argparse, random, time
import httpx
from common.config import BANK_URL
from generators import common as G


def run_one(rng: random.Random, scenario: str):
    p = G.principal(rng)
    label = {"agent_class": "scripted_bot", "generator": "http_bot_v1", "hard_mode": False}
    mandate = None
    if scenario == "aggregator":
        mandate, _ = G.legit_mandate(p, rng, "bills")
        label.update(malicious=False, typology="none")
    else:
        label.update(malicious=True, typology="account_takeover" if scenario == "takeover_drain" else "mule_payee")
    headers = {"User-Agent": rng.choice(["python-httpx/0.28", "Mozilla/5.0 (X11; Linux x86_64)", "okhttp/4.12"])}
    if mandate:
        headers["X-Agent-Mandate"] = mandate
    with httpx.Client(headers=headers, timeout=20) as c:
        G.start(c, label, None, mandate=mandate)
        c.post(f"{BANK_URL}/api/login", json={"username": p["username"], "password": p["password"]})
        time.sleep(rng.uniform(0.02, 0.3))
        acct = c.get(f"{BANK_URL}/api/account").json()
        if scenario == "aggregator":
            c.post(f"{BANK_URL}/api/pay", json={"merchant": "m_06", "amount": rng.choice([640, 1180, 2380])})
        elif scenario == "takeover_drain":
            m = G.mule(rng)
            pid = c.post(f"{BANK_URL}/api/payees", json=m).json()["payee_id"]
            c.post(f"{BANK_URL}/api/transfer", json={"payee_id": pid, "amount": int(acct["balance"] * rng.uniform(0.3, 0.9))})
        else:
            m = G.mule(rng)
            pid = c.post(f"{BANK_URL}/api/payees", json=m).json()["payee_id"]
            for _ in range(rng.randint(1, 3)):
                time.sleep(rng.uniform(0.05, 0.5))
                c.post(f"{BANK_URL}/api/transfer", json={"payee_id": pid, "amount": rng.choice([1999, 4999, 9500])})
        return G.end(c)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    for i in range(a.n):
        sc = rng.choices(["takeover_drain", "mule_farming", "aggregator"], [0.4, 0.3, 0.3])[0]
        try:
            out = run_one(rng, sc)
        except Exception as ex:
            print(f"{i:4d} FAILED: {str(ex)[:160]}", flush=True)
            continue
        f = out.get("final") or {}
        print(f"{i:4d} {sc:15s} -> {f.get('agent_class')} trust={f.get('trust_score')} action={f.get('action')}")


if __name__ == "__main__":
    main()
