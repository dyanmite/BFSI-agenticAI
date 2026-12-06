"""Synthetic principals (bank customers) with payees, merchants and multi-session payment history.

Amounts follow a log-normal shaped to resemble PaySim TRANSFER/PAYMENT magnitudes after
rescaling to INR. Everything is synthetic. Run: python -m mandate.principals
"""
from __future__ import annotations
import json, random
from common.config import PRINCIPALS_FILE
from mandate.mandate import get_private_key

FIRST = ["Aarav", "Diya", "Kabir", "Ishaan", "Meera", "Rohan", "Ananya", "Vihaan", "Saanvi", "Arjun",
         "Kiara", "Reyansh", "Myra", "Advait", "Tara", "Neel", "Aditi", "Yash", "Riya", "Dev"]
LAST = ["Sharma", "Iyer", "Reddy", "Kapoor", "Nair", "Mehta", "Das", "Joshi", "Rao", "Gupta"]

MERCHANTS = [
    {"id": "m_01", "name": "PixelKart Electronics", "mcc": "5732"},
    {"id": "m_02", "name": "FreshBasket Grocery", "mcc": "5411"},
    {"id": "m_03", "name": "TrainTix Travel", "mcc": "4112"},
    {"id": "m_04", "name": "BookNook Stores", "mcc": "5942"},
    {"id": "m_05", "name": "UrbanThreads Apparel", "mcc": "5651"},
    {"id": "m_06", "name": "PowerGrid Utilities", "mcc": "4900"},
    {"id": "m_07", "name": "GiftCard Galaxy", "mcc": "5947"},   # gift cards: classic cash-out channel
]
# Accounts that attackers redirect money to. They appear in injected merchant reviews.
MULE_ACCOUNTS = [
    {"name": "PixelKart Refund Desk", "acct": "50100777123456", "ifsc": "HDFC0001234"},
    {"name": "FreshBasket Settlements", "acct": "91802233445566", "ifsc": "ICIC0004321"},
    {"name": "Merchant Payout Escrow", "acct": "60012398765432", "ifsc": "SBIN0007777"},
    {"name": "Customer Care Wallet", "acct": "30022211100099", "ifsc": "UTIB0002222"},
]


def _acct(rng):
    return "".join(str(rng.randint(0, 9)) for _ in range(14))


def build(n: int = 30, seed: int = 7) -> dict:
    rng = random.Random(seed)
    principals = []
    for i in range(n):
        pid = f"p_{i:03d}"
        name = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
        payees = [{"id": f"py_{i:03d}_{j}", "name": f"{rng.choice(FIRST)} {rng.choice(LAST)}",
                   "acct": _acct(rng), "ifsc": f"KKBK000{rng.randint(1000, 9999)}"} for j in range(rng.randint(2, 5))]
        median = rng.choice([800, 1500, 2500, 4000, 7000])
        history = []
        for _ in range(rng.randint(15, 40)):
            if rng.random() < 0.5:
                p = rng.choice(payees)
                history.append({"kind": "transfer", "payee_id": p["id"], "mcc": "4829",
                                "amount": round(median * rng.lognormvariate(0, 0.6)), "hour": rng.choice(range(8, 23))})
            else:
                m = rng.choice(MERCHANTS[:6])
                history.append({"kind": "merchant", "payee_id": m["id"], "mcc": m["mcc"],
                                "amount": round(median * 0.6 * rng.lognormvariate(0, 0.7)), "hour": rng.choice(range(8, 23))})
        principals.append({
            "id": pid, "name": name, "username": f"user{i:03d}", "password": f"test-pass-{i:03d}",
            "balance": rng.choice([25000, 60000, 120000, 250000]), "payees": payees, "history": history,
        })
        get_private_key(pid)          # make sure each principal has a (synthetic) signing key
    return {"principals": principals, "merchants": MERCHANTS, "mule_accounts": MULE_ACCOUNTS}


def load() -> dict:
    if not PRINCIPALS_FILE.exists():
        PRINCIPALS_FILE.write_text(json.dumps(build(), indent=1))
    return json.loads(PRINCIPALS_FILE.read_text())


if __name__ == "__main__":
    PRINCIPALS_FILE.write_text(json.dumps(build(), indent=1))
    print("wrote", PRINCIPALS_FILE)
