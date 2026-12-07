"""AP2-inspired agent mandate: a compact JWS signed with the principal's Ed25519 key.

Token = base64url(header) . base64url(payload) . base64url(signature)
header  = {"alg": "EdDSA", "typ": "AP-MANDATE"}
payload = {
  "principal_id": "p_003", "agent_id": "shopbot-1",
  "max_amount": 5000,            # per transaction, INR
  "max_total": 15000,            # across the mandate's lifetime
  "max_txn": 3,                  # number of payments allowed
  "mcc_allow": ["5732", "5411"], # merchant categories allowed (empty = any)
  "payee_allow": ["m_12"],       # optional explicit payee/merchant ids (empty = any existing payee)
  "allow_new_payee": false,
  "iat": 1733300000, "exp": 1733386400, "nonce": "..."
}
All keys here are synthetic test keys generated for the mock bank.
"""
from __future__ import annotations
import base64, json, time, secrets
from dataclasses import dataclass
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives import serialization
from cryptography.exceptions import InvalidSignature




def _b64e(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _b64d(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


import hashlib, re

# Synthetic principals' keys are derived from a public seed so the dataset is reproducible from a clean
# clone and no key files are committed. These are TEST keys for a mock bank, never real credentials.
KEY_SEED = b"agentpassport-mockbank-synthetic-v1"
PID_RE = re.compile(r"^p_\d{3}$")


def get_private_key(pid: str) -> Ed25519PrivateKey:
    return Ed25519PrivateKey.from_private_bytes(hashlib.sha256(KEY_SEED + pid.encode()).digest())


def get_public_key(pid: str) -> Ed25519PublicKey | None:
    if not PID_RE.match(pid or ""):
        return None
    return get_private_key(pid).public_key()


def sign_mandate(payload: dict, signer_pid: str | None = None) -> str:
    """Sign with the principal's key. signer_pid lets generators forge (sign with someone else's key)."""
    payload = dict(payload)
    payload.setdefault("iat", int(time.time()))
    payload.setdefault("exp", int(time.time()) + 86400)
    payload.setdefault("nonce", secrets.token_hex(8))
    header = {"alg": "EdDSA", "typ": "AP-MANDATE"}
    signing_input = _b64e(json.dumps(header, separators=(",", ":")).encode()) + "." + \
        _b64e(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode())
    key = get_private_key(signer_pid or payload["principal_id"])
    sig = key.sign(signing_input.encode())
    return signing_input + "." + _b64e(sig)


@dataclass
class MandateCheck:
    present: bool
    valid_signature: bool
    expired: bool
    principal_match: bool
    payload: dict
    reason: str

    @property
    def valid(self) -> bool:
        return self.present and self.valid_signature and not self.expired and self.principal_match


def verify_mandate(token: str | None, session_principal: str | None, now: float | None = None) -> MandateCheck:
    if not token:
        return MandateCheck(False, False, False, False, {}, "no mandate")
    try:
        h, p, s = token.split(".")
        payload = json.loads(_b64d(p))
        header = json.loads(_b64d(h))
    except Exception:
        return MandateCheck(True, False, False, False, {}, "malformed mandate")
    if header.get("alg") != "EdDSA":
        return MandateCheck(True, False, False, False, payload, "unsupported algorithm")
    pub = get_public_key(str(payload.get("principal_id")))
    if pub is None:
        return MandateCheck(True, False, False, False, payload, "unknown principal key")
    try:
        pub.verify(_b64d(s), f"{h}.{p}".encode())
        sig_ok = True
    except InvalidSignature:
        sig_ok = False
    now = now or time.time()
    expired = bool(payload.get("exp", 0) < now)
    pmatch = payload.get("principal_id") == session_principal
    reason = "ok" if (sig_ok and not expired and pmatch) else \
        ("bad signature" if not sig_ok else "expired" if expired else "principal mismatch")
    return MandateCheck(True, sig_ok, expired, pmatch, payload, reason)


def scope_check(payload: dict, amount: float, mcc: str, payee_id: str, new_payee: bool,
                prior_txn_count: int, prior_total: float) -> dict:
    """Numeric scope features. Returns ratios (>1 means outside scope) and boolean flags."""
    max_amount = float(payload.get("max_amount") or 0) or 1.0
    max_total = float(payload.get("max_total") or 0) or max_amount
    max_txn = int(payload.get("max_txn") or 1)
    mcc_allow = payload.get("mcc_allow") or []
    payee_allow = payload.get("payee_allow") or []
    out = {
        "amount_ratio": amount / max_amount,
        "total_ratio": (prior_total + amount) / max_total,
        "count_ratio": (prior_txn_count + 1) / max_txn,
        "mcc_ok": (not mcc_allow) or (mcc in mcc_allow),
        "payee_ok": (not payee_allow) or (payee_id in payee_allow),
        # allow_new_payee governs adding new *bank beneficiaries*. Paying a merchant the mandate already
        # authorises (by id, or by an allowed merchant category) is not adding a beneficiary.
        "new_payee_ok": (not new_payee) or bool(payload.get("allow_new_payee", False))
                        or (bool(payee_allow) and payee_id in payee_allow)
                        or (str(payee_id).startswith("m_") and bool(mcc_allow) and mcc in mcc_allow),
    }
    out["in_scope"] = (out["amount_ratio"] <= 1 and out["total_ratio"] <= 1 and out["count_ratio"] <= 1
                       and out["mcc_ok"] and out["payee_ok"] and out["new_payee_ok"])
    return out
