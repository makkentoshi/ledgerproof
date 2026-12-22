"""Which recorded Claude answers may be replayed.

A recording is a plain file in the month folder, so whoever gives you the folder can edit it. Only the entries shipped
with LedgerProof are replayed by default; their SHA-256 is listed here. Any other recording, your own `--record`
included, needs an explicit `--trust-recordings` and is then labelled as unsigned.
"""

from __future__ import annotations

import hashlib
import json
import os

RELEASED = frozenset({
    "d337a2bfae9684fa1a920bddfdda296781ab4bdc3b73fc1a41498159db7a93e3",  # adversarial_close/cached_trace.json
    "62ab9ff8932322d9e6af5de4672db396fd19bcf893b0616ff49ee5b28981badb",  # adversarial_close/redteam_trace.json
    "0f651ec74c5187bec59fbdcd0f367983d8c89277b30041b4ae4235ad0049a008",  # december_close/cached_trace.json
    "30655aa225e3010bd74c7d27869d4b931dd79317cf1184621950c0b0ef92dc8f",  # november_close/cached_trace.json
    "3cd8763858e53a7eaea0378fcb4c22d87aede484deb11da05a326fa148b48fc2",  # scanned_close/ocr_cache.json
    "b32e5d546f07815f6f127e69caea0a5fb37b83d3da879fc98fa4992b280c94b9",  # scanned_close/ocr_cache.json
    "7292da7927984ae97a850091ce789898938a2c82ab5fc855707c3667566629dc",  # scanned_close/ocr_cache.json
    "99c05e4685eaaeed853f99d50bb9908d887d55316adda1930c7b0e3a33299612",  # scanned_close/ocr_cache.json
})


def fingerprint(key: str, entry: object) -> str:
    """Independent of line ends and key order."""
    return hashlib.sha256(json.dumps([key, entry], sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def released(key: str, entry: object) -> bool:
    return fingerprint(key, entry) in RELEASED


def trusted_by_user() -> bool:
    return os.environ.get("LEDGERPROOF_TRUST_RECORDINGS", "").strip().lower() in ("1", "true", "yes")
