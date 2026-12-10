"""Dual-mode LLM Judge for Two-Sided Cards (host-agent MCP or local Ollama).

Standard library only (Python 3.9+). Never embeds personal absolute paths.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from core.cards import (
    _atomic_write_text,
    load_archive_cards,
    render_unit_markdown,
)
from core.schema import CARD_ID_RE
from core.score import score_candidate
from core.workspace import (
    HarvesterError,
    PathBoundaryError,
    ValidationFailedError,
    Workspace,
    read_json,
    repo_lock,
    write_json,
    write_jsonl,
)

_FRONT_REQUIRED_KEYS = (
    "title",
    "what_it_solves",
    "what_breaks_without_it",
    "when_to_ask_for_it",
    "ask_your_agent_prompt",
)

TransportFn = Callable[[str, Optional[dict], float], dict]


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def build_judge_prompt(card: dict) -> str:
    """Build a strict JSON-schema prompt for grounded front & back card authoring."""
    card_id = str(card.get("card_id") or "")
    unit_type = str(card.get("unit_type") or "invariant")
    back = card.get("back") or {}
    front = card.get("front") or {}
    top_prov = card.get("provenance") or {}
    back_prov = back.get("provenance") or {}

    language = str(back.get("language") or "")
    code_excerpt = str(back.get("code_excerpt") or "").strip() or "(no code excerpt)"
    test_excerpt = str(back.get("test_excerpt") or "").strip() or "(no test excerpt)"
    citations = back.get("citations") or []

    cits_text = "\n".join(
        f"- {c.get('path', '')}:{c.get('lines', '1')} (commit {str(c.get('commit') or '')[:12] or 'HEAD'})"
        for c in citations
    ) or "- (none)"

    prov_summary = json.dumps(
        {
            "source_repo": top_prov.get("source_repo", card.get("slug", "")),
            "source_commit": top_prov.get("source_commit", ""),
            "license": top_prov.get("license", "missing"),
            "blame_sha": back_prov.get("blame_sha", ""),
            "blame_summary": back_prov.get("blame_summary", ""),
            "has_failure_story": bool(back_prov.get("has_failure_story")),
            "failure_story": back_prov.get("failure_story", ""),
            "enforcement_status": back_prov.get("enforcement_status", "unknown"),
        },
        indent=2,
    )

    schema_spec = json.dumps(
        {
            "front": {
                "title": "Short imperative pattern title (<= 96 chars)",
                "what_it_solves": "Plain-English explanation of the problem solved",
                "what_breaks_without_it": "Concrete failure mode prevented by this pattern",
                "when_to_ask_for_it": "Trigger condition for when a developer should apply this",
                "ask_your_agent_prompt": "Actionable prompt to give a coding agent",
            },
            "back": {
                "technical_summary": "Grounded architectural summary citing exact symbols/files",
                "implementation_rules": [
                    "Concrete rule 1 grounded in the excerpt",
                    "Concrete rule 2 grounded in the excerpt",
                ],
                "verify": {
                    "status": "extracted_unexecuted or unverified",
                    "command": "Exact check command from repo or empty string",
                    "cases": ["Expected passing case", "Expected rejection/failure case"],
                },
            },
        },
        indent=2,
    )

    return (
        "You are an engineering pattern judge. Author a grounded Two-Sided Card in STRICT JSON.\n"
        "Ground every claim strictly in the provided code excerpt, test excerpt, provenance, and citations.\n"
        "Do NOT invent file paths, line numbers, commits, or shell commands.\n\n"
        f"Card ID: {card_id}\n"
        f"Unit Type: {unit_type}\n"
        f"Draft Title: {front.get('title', '')}\n\n"
        f"Citations:\n{cits_text}\n\n"
        f"Provenance:\n{prov_summary}\n\n"
        f"Code Excerpt ({language or 'text'}):\n```{language}\n{code_excerpt}\n```\n\n"
        f"Test / CI Excerpt:\n```{language}\n{test_excerpt}\n```\n\n"
        "Return ONLY valid JSON matching this exact schema (no markdown fences, no commentary):\n"
        f"{schema_spec}\n"
    )


def _validate_non_empty_str(obj: dict, key: str, section: str) -> str:
    val = obj.get(key)
    if not isinstance(val, str) or not val.strip():
        raise ValidationFailedError(f"judge payload missing non-empty {section}.{key}")
    return val.strip()


def _score_updated_card(card: dict, *, pool_similarity: float = 0.0) -> dict:
    back = card.get("back") or {}
    front = card.get("front") or {}
    citations = back.get("citations") or []
    back_prov = back.get("provenance") or {}

    primary_file = str(citations[0].get("path") or "") if citations else ""
    peer_locs = [
        f"{c.get('path', '')}:{str(c.get('lines') or '1').split('-', 1)[0]}"
        for c in citations[1:]
        if c.get("path")
    ]
    verify = back.get("verify") or {}
    has_verify_cmd = bool(str(verify.get("command") or "").strip())

    synthetic_cand = {
        "family": "rules",
        "usual_unit_type": card.get("unit_type", "invariant"),
        "file": primary_file,
        "peer_locations": peer_locs,
        "why": str(front.get("what_it_solves") or ""),
        "snippet": str(back.get("code_excerpt") or ""),
        "symbol": str(front.get("title") or ""),
        "occurrence_count": max(1, len(citations)),
        "provenance": {
            "has_failure_story": bool(back_prov.get("has_failure_story")),
        },
        "enforcement": {
            "status": str(back_prov.get("enforcement_status") or "unknown"),
        },
        "verify": verify if has_verify_cmd else None,
    }
    return score_candidate(synthetic_cand, pool_similarity=pool_similarity)


def apply_judged_card_update(
    card: dict,
    payload: dict,
    *,
    judge_model: str,
    pool_similarity: float = 0.0,
) -> dict:
    """Validate judged front/back payload, preserve immutable evidence, and re-score."""
    if not isinstance(payload, dict):
        raise ValidationFailedError("judge payload must be a JSON object")
    if not str(judge_model or "").strip():
        raise ValidationFailedError("judge_model must be non-empty")

    raw_front = payload.get("front")
    raw_back = payload.get("back")
    if not isinstance(raw_front, dict):
        raise ValidationFailedError("judge payload missing 'front' object")
    if not isinstance(raw_back, dict):
        raise ValidationFailedError("judge payload missing 'back' object")

    new_front = dict(card.get("front") or {})
    for key in _FRONT_REQUIRED_KEYS:
        new_front[key] = _validate_non_empty_str(raw_front, key, "front")
    new_front["title"] = new_front["title"][:96]

    tech_summary = _validate_non_empty_str(raw_back, "technical_summary", "back")
    raw_rules = raw_back.get("implementation_rules")
    if not isinstance(raw_rules, list) or not raw_rules:
        raise ValidationFailedError("judge payload missing non-empty back.implementation_rules list")
    clean_rules = [str(r).strip() for r in raw_rules if isinstance(r, str) and r.strip()]
    if not clean_rules:
        raise ValidationFailedError("judge payload back.implementation_rules has no non-empty strings")

    # Preserve all immutable fields from existing card
    old_back = dict(card.get("back") or {})
    new_back: Dict[str, Any] = {
        "technical_summary": tech_summary,
        "implementation_rules": clean_rules,
        "language": old_back.get("language", ""),
        "code_excerpt": old_back.get("code_excerpt", ""),
        "test_excerpt": old_back.get("test_excerpt", ""),
        "evidence_hash": old_back.get("evidence_hash", ""),
        "provenance": dict(old_back.get("provenance") or {}),
        "citations": list(old_back.get("citations") or []),
        "verify": dict(old_back.get("verify") or {"status": "unverified", "command": "", "cases": []}),
    }

    raw_verify = raw_back.get("verify")
    if isinstance(raw_verify, dict):
        cmd = str(raw_verify.get("command") or "").strip()
        if cmd.startswith("grep -n ."):
            cmd = ""
        cases = [str(c).strip() for c in (raw_verify.get("cases") or []) if str(c).strip()]
        if cmd:
            new_back["verify"] = {
                "status": str(raw_verify.get("status") or "extracted_unexecuted"),
                "command": cmd,
                "cases": cases,
            }
        else:
            new_back["verify"] = {
                "status": "unverified",
                "command": "",
                "cases": cases,
            }

    updated = dict(card)
    updated["front"] = new_front
    updated["back"] = new_back
    updated["judged"] = True
    updated["judge_model"] = str(judge_model).strip()
    updated["judged_at"] = _utc_now_iso()
    updated["score"] = _score_updated_card(updated, pool_similarity=pool_similarity)
    return updated


def persist_judged_card(
    ws: Workspace,
    repo_slug: str,
    card_id: str,
    payload: dict,
    *,
    judge_model: str,
    pool_similarity: float = 0.0,
) -> dict:
    """Atomically apply and persist a judged card update in archive and Gold Shelf."""
    if not CARD_ID_RE.match(str(card_id or "")):
        raise ValidationFailedError(f"invalid card_id: {card_id!r}")
    if not repo_slug or "/" in repo_slug or "\\" in repo_slug or ".." in repo_slug:
        raise PathBoundaryError(f"invalid repo slug: {repo_slug!r}")

    repo_dir = ws.repos_dir / repo_slug
    with repo_lock(repo_dir):
        archive = load_archive_cards(repo_dir)
        arch_idx = next((i for i, c in enumerate(archive) if c.get("card_id") == card_id), None)
        gold_json_path = repo_dir / "cards" / f"{card_id}.json"
        gold_card = read_json(gold_json_path) if gold_json_path.is_file() else {}

        base_card = archive[arch_idx] if arch_idx is not None else (gold_card or None)
        if base_card is None:
            raise KeyError(f"card not found in archive or Gold Shelf for {repo_slug}: {card_id}")

        updated = apply_judged_card_update(
            base_card,
            payload,
            judge_model=judge_model,
            pool_similarity=pool_similarity,
        )

        if arch_idx is not None:
            archive[arch_idx] = updated
            write_jsonl(repo_dir / "archive" / "cards.jsonl", archive)

        if gold_json_path.is_file():
            write_json(gold_json_path, updated)
            _atomic_write_text(repo_dir / "cards" / f"{card_id}.md", render_unit_markdown(updated))

        return updated


def _default_ollama_transport(url: str, body: Optional[dict], timeout: float) -> dict:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"} if body is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw)
    except urllib.error.URLError as exc:
        raise HarvesterError(f"Ollama request failed ({url}): {exc}") from exc
    except json.JSONDecodeError as exc:
        raise HarvesterError(f"Invalid JSON from Ollama ({url}): {exc}") from exc


def judge_cards_via_ollama(
    cards: List[dict],
    *,
    host: str = "http://127.0.0.1:11434",
    model: Optional[str] = None,
    timeout_sec: float = 45.0,
    transport_fn: Optional[TransportFn] = None,
) -> List[dict]:
    """Judge cards using a local Ollama server over stdlib urllib.request."""
    if not cards:
        return []

    transport = transport_fn or _default_ollama_transport
    base_url = host.rstrip("/")

    chosen_model = (model or "").strip()
    if not chosen_model:
        tags_resp = transport(f"{base_url}/api/tags", None, timeout_sec)
        models = tags_resp.get("models") or []
        if not models or not isinstance(models[0], dict) or not models[0].get("name"):
            raise HarvesterError(f"No models returned by Ollama at {base_url}/api/tags")
        chosen_model = str(models[0]["name"])

    judged: List[dict] = []
    for card in cards:
        prompt = build_judge_prompt(card)
        gen_resp = transport(
            f"{base_url}/api/generate",
            {
                "model": chosen_model,
                "prompt": prompt,
                "format": "json",
                "stream": False,
            },
            timeout_sec,
        )
        raw_text = gen_resp.get("response")
        if isinstance(raw_text, dict):
            payload = raw_text
        elif isinstance(raw_text, str):
            try:
                payload = json.loads(raw_text)
            except json.JSONDecodeError as exc:
                raise ValidationFailedError(f"Ollama returned non-JSON response for {card.get('card_id')}: {exc}") from exc
        else:
            raise ValidationFailedError(f"Ollama missing 'response' field for {card.get('card_id')}")

        judged.append(apply_judged_card_update(card, payload, judge_model=chosen_model))

    return judged
