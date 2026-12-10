"""Canonical schemas, signature hashing, and candidate grouping for teardown-lab."""
from __future__ import annotations

import hashlib
import re
from typing import Dict, List, Optional

EXTRACTOR_FAMILIES = (
    "rules",
    "checks",
    "contracts",
    "surfaces",
    "guards",
    "prompts",
    "evals",
    "scripts",
    "decisions",
    "absences",
)

UNIT_TYPES = (
    "skill",
    "agent",
    "guard",
    "invariant",
    "schema",
    "eval",
    "template",
    "playbook",
    "memory",
    "workflow",
)

FAMILY_DEFAULT_UNIT: Dict[str, str] = {
    "rules": "invariant",
    "checks": "guard",
    "contracts": "schema",
    "surfaces": "skill",
    "guards": "guard",
    "prompts": "template",
    "evals": "eval",
    "scripts": "workflow",
    "decisions": "memory",
    "absences": "invariant",
}

CARD_ID_RE = re.compile(r"^card-(?:synth-)?[0-9a-f]{12}$")

OPTIONAL_CARD_FIELDS = frozenset({
    "judged",
    "judge_model",
    "judged_at",
    "evidence_hash",
    "ledger_ids",
    "prompt_injection_flag",
    "license_tier",
    "license_warning",
    "already_in_library",
    "synthesized_from",
})

_NORM_WS_RE = re.compile(r"\s+")
_NUM_RE = re.compile(r"\b\d+\b")
_HEX12_RE = re.compile(r"^[0-9a-f]{12,}$")


def card_id_for_signature(signature_hash: str) -> str:
    """Derive a deterministic card-<12hex> identifier from a signature hash."""
    raw = str(signature_hash or "").strip().lower()
    if raw.startswith("sig_"):
        raw = raw[4:]
    if _HEX12_RE.match(raw):
        return f"card-{raw[:12]}"
    digest = hashlib.sha256(str(signature_hash or "").encode("utf-8")).hexdigest()[:12]
    return f"card-{digest}"


def is_valid_card_id(card_id: str) -> bool:
    """Return True iff card_id matches CARD_ID_RE."""
    return isinstance(card_id, str) and bool(CARD_ID_RE.match(card_id))


def validate_card_fields(card: dict) -> dict:
    """Validate required and optional card fields, raising ValueError on invalid card_id."""
    cid = str(card.get("card_id") or "").strip()
    if not is_valid_card_id(cid):
        raise ValueError(f"invalid card_id: {cid!r}")
    utype = card.get("unit_type")
    if utype is not None and utype not in UNIT_TYPES:
        raise ValueError(f"invalid unit_type: {utype!r}")
    return card


def normalize_signature_key(text: str) -> str:
    cleaned = _NORM_WS_RE.sub(" ", text.strip().lower())
    cleaned = _NUM_RE.sub("<n>", cleaned)
    return cleaned[:180]


def compute_signature_hash(family: str, kind: str, key: str) -> str:
    norm = normalize_signature_key(key)
    digest = hashlib.sha256(f"{family}|{kind}|{norm}".encode("utf-8")).hexdigest()
    return f"sig_{digest[:16]}"


def make_raw_candidate(
    *,
    family: str,
    kind: str,
    file: str,
    line_start: int,
    line_end: int,
    symbol: str,
    signature_key: str,
    why: str,
    usual_unit_type: Optional[str] = None,
    snippet: str = "",
    tokens: Optional[List[str]] = None,
    provenance: Optional[dict] = None,
    enforcement: Optional[dict] = None,
    prompt_injection_flag: bool = False,
) -> dict:
    unit_type = usual_unit_type or FAMILY_DEFAULT_UNIT.get(family, "invariant")
    sig_hash = compute_signature_hash(family, kind, signature_key)
    row = {
        "family": family,
        "kind": kind,
        "usual_unit_type": unit_type,
        "file": file,
        "line_start": max(1, int(line_start)),
        "line_end": max(1, int(line_end)),
        "symbol": symbol,
        "signature_hash": sig_hash,
        "card_id": card_id_for_signature(sig_hash),
        "why": why.strip()[:220],
        "snippet": snippet.strip()[:240],
        "tokens": sorted(set(tokens or []))[:20],
    }
    if provenance is not None:
        row["provenance"] = provenance
    if enforcement is not None:
        row["enforcement"] = enforcement
    if prompt_injection_flag:
        row["prompt_injection_flag"] = True
    return row


def group_and_assign_ids(
    raw_rows: List[dict],
    *,
    slug: str,
    source_commit: Optional[str],
    license_id: str,
) -> List[dict]:
    by_sig: Dict[str, List[dict]] = {}
    for row in raw_rows:
        by_sig.setdefault(row["signature_hash"], []).append(row)

    family_rank = {fam: i for i, fam in enumerate(EXTRACTOR_FAMILIES)}
    grouped: List[dict] = []

    for sig, members in by_sig.items():
        members_sorted = sorted(members, key=lambda r: (r["file"], r["line_start"], r["kind"]))
        rep = dict(members_sorted[0])
        rep["occurrence_count"] = len(members_sorted)
        rep["group"] = f"{rep['family']}:{rep['kind']}"
        rep["slug"] = slug
        rep["source_commit"] = source_commit
        rep["license"] = license_id

        if len(members_sorted) > 1:
            rep["peer_locations"] = [
                f"{m['file']}:{m['line_start']}" for m in members_sorted[1:10]
            ]

        if any(m.get("prompt_injection_flag") for m in members_sorted):
            rep["prompt_injection_flag"] = True

        # Prefer provenance with failure story if any member has one
        for m in members_sorted:
            if (m.get("provenance") or {}).get("has_failure_story"):
                rep["provenance"] = m["provenance"]
                break

        # Prefer enforced status if any member is enforced
        for m in members_sorted:
            if (m.get("enforcement") or {}).get("status") == "enforced":
                rep["enforcement"] = m["enforcement"]
                break

        grouped.append(rep)

    grouped.sort(
        key=lambda r: (
            family_rank.get(r["family"], 99),
            r["file"],
            r["line_start"],
            r["kind"],
            r["signature_hash"],
        )
    )

    for idx, row in enumerate(grouped, 1):
        row["id"] = f"c-{idx:04d}"
        if not is_valid_card_id(str(row.get("card_id") or "")):
            row["card_id"] = card_id_for_signature(str(row.get("signature_hash") or ""))

    return grouped
