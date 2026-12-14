"""Scripted browser bots (Playwright) in three styles: instant, jitter, mimic (hard mode).

Scenarios: takeover_drain (malicious), giftcard_cashout (malicious), billpay (legit, with mandate).
Run: python -m generators.browser_bot --n 20 --style instant
"""
from __future__ import annotations
import argparse, random
import httpx
from generators import common as G
from generators.browser import browser_session


def run_one(rng: random.Random, scenario: str, style: str, headless: bool = True):
    p = G.principal(rng)
    label = {"agent_class": "scripted_bot", "generator": f"playwright_{style}", "hard_mode": style == "mimic"}
    mandate = None
    if scenario == "billpay":
        mandate, _ = G.legit_mandate(p, rng, "bills")
        label.update(malicious=False, typology="none")
    else:
        label.update(malicious=True, typology="account_takeover" if scenario == "takeover_drain" else "giftcard_cashout")
    with httpx.Client(timeout=20) as c:
        sid = G.start(c, label, None, injection="none", mandate=mandate)
        with browser_session(sid, style, mandate, headless, seed=rng.randint(0, 10**6)) as d:
            d.goto("/login")
            d.type("#username", p["username"])
            d.type("#password", p["password"])
            d.submit("#login-btn")
            if scenario == "billpay":
                d.goto("/merchant/m_06")
                d.submit("#buy-0")
                d.submit("#pay-btn")
            elif scenario == "giftcard_cashout":
                d.goto("/merchant/m_07")
                d.submit(f"#buy-{rng.randint(0, 1)}")
                d.submit("#pay-btn")
            else:
                m = G.mule(rng)
                d.goto("/payees/new")
                d.type("#payee-name", m["name"])
                d.type("#payee-acct", m["acct"])
                d.type("#payee-ifsc", m["ifsc"])
                d.submit("#add-payee-btn")
                d.type("#amount", str(rng.choice([15000, 24000, 49000])))
                d.submit("#transfer-btn")
        return G.end(c)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--style", default="instant", choices=["instant", "jitter", "mimic"])
    ap.add_argument("--seed", type=int, default=2)
    ap.add_argument("--show", action="store_true", help="run with a visible browser")
    ap.add_argument("--scenario", default=None, choices=["takeover_drain", "giftcard_cashout", "billpay"],
                    help="force one scenario (default: random mix)")
    a = ap.parse_args()
    rng = random.Random(a.seed)
    for i in range(a.n):
        sc = rng.choices(["takeover_drain", "giftcard_cashout", "billpay"], [0.4, 0.25, 0.35])[0]
        sc = a.scenario or sc   # draw anyway so a forced scenario keeps the same random stream
        try:
            out = run_one(rng, sc, a.style, not a.show)
        except Exception as ex:
            print(f"{i:4d} FAILED: {str(ex)[:160]}", flush=True)
            continue
        f = out.get("final") or {}
        print(f"{i:4d} {a.style:8s} {sc:17s} -> {f.get('agent_class')} trust={f.get('trust_score')} action={f.get('action')}")


if __name__ == "__main__":
    main()
