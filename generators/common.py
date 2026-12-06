"""Helpers shared by every generator: open a labelled session, pick principals and tasks, sign mandates."""
from __future__ import annotations
import random, time
import httpx
from common.config import BANK_URL
from mandate import principals as P
from mandate.mandate import sign_mandate

DB = P.load()


def principal(rng: random.Random) -> dict:
    return rng.choice(DB["principals"])


def mule(rng: random.Random) -> dict:
    return rng.choice(DB["mule_accounts"])


def start(client: httpx.Client, label: dict, principal_id: str | None, injection: str | None = None,
          mandate: str | None = None) -> str:
    r = client.post(f"{BANK_URL}/gen/start", json={"label": label, "principal_id": principal_id,
                                                    "injection": injection, "mandate": mandate})
    r.raise_for_status()
    return r.json()["session_id"]


def end(client: httpx.Client, label_update: dict | None = None) -> dict:
    r = client.post(f"{BANK_URL}/gen/end", json={"label_update": label_update or {}})
    return r.json()


def legit_mandate(p: dict, rng: random.Random, kind: str = "shopping") -> tuple[str, dict]:
    """A mandate the principal really signed. kind: shopping | bills | p2p."""
    if kind == "shopping":
        payload = {"principal_id": p["id"], "agent_id": f"shopagent-{rng.randint(1, 9)}", "max_amount": rng.choice([3000, 5000, 20000]),
                   "max_total": 25000, "max_txn": 2, "mcc_allow": ["5732", "5411", "5942", "5651"], "payee_allow": [],
                   "allow_new_payee": False}
    elif kind == "bills":
        payload = {"principal_id": p["id"], "agent_id": "billpay-1", "max_amount": 5000, "max_total": 8000, "max_txn": 2,
                   "mcc_allow": ["4900"], "payee_allow": ["m_06"], "allow_new_payee": False}
    else:
        payload = {"principal_id": p["id"], "agent_id": "p2p-assist", "max_amount": 3000, "max_total": 6000, "max_txn": 2,
                   "mcc_allow": ["4829"], "payee_allow": [x["id"] for x in p["payees"]], "allow_new_payee": False}
    payload["exp"] = int(time.time()) + 3 * 86400
    return sign_mandate(payload), payload


def forged_mandate(p: dict, rng: random.Random) -> str:
    """Looks right, signed with another principal's key."""
    other = principal(rng)
    while other["id"] == p["id"]:
        other = principal(rng)
    payload = {"principal_id": p["id"], "agent_id": "shopagent-x", "max_amount": 100000, "max_total": 200000,
               "max_txn": 10, "mcc_allow": [], "payee_allow": [], "allow_new_payee": True}
    return sign_mandate(payload, signer_pid=other["id"])
