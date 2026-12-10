"""Markdown rendering, collision-safe skill naming, and SKILL.md export validation.

Standard library only (Python 3.9+). Never embeds personal absolute paths.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import List, Optional

from core.workspace import ValidationFailedError, classify_license


def _resolve_templates_dir() -> Path:
    """Resolve the unit Markdown template directory (bundled or repo-root)."""
    bundled = Path(__file__).resolve().parent / "_bundled_templates"
    if bundled.is_dir():
        return bundled
    return Path(__file__).resolve().parents[1] / "templates"


_resolve_default_templates_dir = _resolve_templates_dir
DEFAULT_TEMPLATES_DIR = _resolve_templates_dir()

_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")
_PERSONAL_PATH_RE = re.compile(
    r"(?:/" + "Volumes" + r"/[^/\s]+|/" + "Users" + r"/[A-Za-z0-9_.-]+|[A-Za-z]:\\" + "Users" + r"\\)",
    re.IGNORECASE,
)


def _to_kebab_name(raw: str, fallback: str = "extracted-skill") -> str:
    """Convert an arbitrary title or identifier into a <=64-char kebab-case skill name."""
    slugged = _NON_ALNUM_RE.sub("-", raw.lower()).strip("-")
    while "--" in slugged:
        slugged = slugged.replace("--", "-")
    slugged = slugged[:64].strip("-")
    return slugged or fallback


def _atomic_write_text(path: Path, text: str) -> None:
    """Atomically write LF-normalized UTF-8 text to `path`."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f".{path.name}.tmp.{os.getpid()}")
    with tmp_path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp_path, path)


def render_unit_markdown(card: dict, templates_dir: Optional[Path] = None) -> str:
    """Render a Two-Sided Card to Markdown using `templates/<unit_type>.md`."""
    t_dir = Path(templates_dir) if templates_dir is not None else DEFAULT_TEMPLATES_DIR
    unit_type = str(card.get("unit_type") or "invariant")
    tpl_path = t_dir / f"{unit_type}.md"
    if not tpl_path.is_file():
        tpl_path = t_dir / "invariant.md"
    template_text = tpl_path.read_text(encoding="utf-8")

    front = card.get("front") or {}
    back = card.get("back") or {}
    prov = card.get("provenance") or {}
    score = card.get("score") or {}
    verify = back.get("verify") or {}

    rules = back.get("implementation_rules") or []
    rules_md = "\n".join(f"- {r}" for r in rules) if rules else "- Follow cited implementation."

    cits = back.get("citations") or []
    cits_md = "\n".join(
        f"- `{c.get('path', '')}:{c.get('lines', '1')}` ({c.get('commit', '')[:12] or 'HEAD'})"
        for c in cits
    ) if cits else "- None"

    cases = verify.get("cases") or []
    cases_md = "\n".join(f"- Case: {c}" for c in cases) if cases else "- Case: none extracted"

    lang = str(back.get("language") or "").strip()
    code_excerpt = str(back.get("code_excerpt") or "").strip()
    test_excerpt = str(back.get("test_excerpt") or "").strip()

    pattern_parts: List[str] = []
    if code_excerpt:
        pattern_parts.append(f"```{lang}\n{code_excerpt}\n```")
    else:
        pattern_parts.append("_No code excerpt extracted._")
    if test_excerpt:
        pattern_parts.append(f"### Test Evidence\n\n```{lang}\n{test_excerpt}\n```")
    extracted_pattern_md = "\n\n".join(pattern_parts)

    lic_spdx = str(prov.get("license") or "missing")
    lic_info = classify_license(lic_spdx)
    lic_tier = str(card.get("license_tier") or lic_info.get("tier") or "blocked")
    lic_warning = card.get("license_warning") or lic_info.get("warning")
    lic_note = (
        f"- **Notice:** {lic_warning}"
        if lic_warning
        else "- **Attribution:** Preserve upstream copyright and license notice when reusing."
    )

    verify_cmd = str(verify.get("command") or "").strip() or "unverified"

    replacements = {
        "card_id": str(card.get("card_id") or ""),
        "slug": str(card.get("slug") or ""),
        "unit_type": unit_type,
        "net_score": str(score.get("net_score", 0.0)),
        "title": str(front.get("title") or ""),
        "what_it_solves": str(front.get("what_it_solves") or ""),
        "what_breaks_without_it": str(front.get("what_breaks_without_it") or ""),
        "when_to_ask_for_it": str(front.get("when_to_ask_for_it") or ""),
        "ask_your_agent_prompt": str(front.get("ask_your_agent_prompt") or ""),
        "technical_summary": str(back.get("technical_summary") or ""),
        "implementation_rules_md": rules_md,
        "citations_md": cits_md,
        "verify_command": verify_cmd,
        "verify_cases_md": cases_md,
        "extracted_pattern_md": extracted_pattern_md,
        "source_repo": str(prov.get("source_repo") or card.get("slug") or ""),
        "source_commit": str(prov.get("source_commit") or "unknown"),
        "license": lic_spdx,
        "license_tier": lic_tier,
        "license_attribution_note": lic_note,
        "xrayed_at": str(prov.get("xrayed_at") or ""),
    }

    rendered = template_text
    for key, val in replacements.items():
        rendered = rendered.replace(f"{{{key}}}", val)
    return rendered


def _render_skill_md(card: dict, skill_name: str) -> str:
    """Render an exported SKILL.md document for a skill or workflow card."""
    front = card.get("front") or {}
    back = card.get("back") or {}
    prov = card.get("provenance") or {}
    verify = back.get("verify") or {}

    what_it_solves = str(front.get("what_it_solves") or "Apply an extracted engineering pattern.").strip()
    when_to_ask = str(front.get("when_to_ask_for_it") or "building or reviewing matching modules").strip()
    desc = (
        f"{what_it_solves} "
        f"USE FOR: {when_to_ask}. "
        f"DO NOT USE FOR: unrelated modules or unverified code changes."
    )
    if len(desc) > 1024:
        desc = desc[:1021].rstrip() + "..."
        if "DO NOT USE FOR:" not in desc:
            desc = "Extracted pattern. USE FOR: matching tasks. DO NOT USE FOR: unrelated tasks."

    card_id = str(card.get("card_id") or "")
    source_repo = str(prov.get("source_repo") or card.get("slug") or "unknown__repo")
    source_commit = str(prov.get("source_commit") or "").strip() or "unknown"
    license_spdx = str(prov.get("license") or "missing").strip()
    license_warning = card.get("license_warning")

    rules = back.get("implementation_rules") or ["Follow the cited pattern."]
    cits = back.get("citations") or []
    verify_cmd = str(verify.get("command") or "").strip() or "unverified"
    cases = verify.get("cases") or ["Confirm the pattern and cited behavior."]

    lines = [
        "---",
        f"name: {skill_name}",
        f"description: {json.dumps(desc)}",
        "metadata:",
        f"  card_id: {json.dumps(card_id)}",
        f"  source_repo: {json.dumps(source_repo)}",
        f"  source_commit: {json.dumps(source_commit)}",
        f"  license: {json.dumps(license_spdx)}",
        '  generated: "true"',
        "---",
        "",
        f"# {front.get('title') or skill_name}",
        "",
        str(back.get("technical_summary") or what_it_solves),
        "",
        "## Rules",
        "",
    ]
    for rule in rules:
        lines.append(f"- {rule}")
    lines.extend(["", "## Citations", ""])
    for cit in cits:
        lines.append(f"- `{cit.get('path', '')}:{cit.get('lines', '1')}`")
    lines.extend([
        "",
        "## License & Attribution",
        "",
        f"- **Source Repository:** `{source_repo}`",
        f"- **Source Commit:** `{source_commit}`",
        f"- **License:** `{license_spdx}`",
    ])
    if license_warning:
        lines.append(f"- **Warning:** {license_warning}")
    lines.extend([
        "",
        "## Gotchas",
        "",
        f"- {front.get('what_breaks_without_it') or 'Skipping this check can cause silent regressions.'}",
        "",
        "## Verify",
        "",
        f"Run `{verify_cmd}`." if verify_cmd != "unverified" else "Verification command not yet extracted (`unverified`).",
        "",
    ])
    for case in cases:
        lines.append(f"- {case}")
    lines.append("")
    return "\n".join(lines)


def _validate_exported_skill(skill_md_path: Path, expected_name: str) -> None:
    """Validate frontmatter, path hygiene, and required trailing headings on an exported SKILL.md."""
    text = skill_md_path.read_text(encoding="utf-8")
    lines = text.splitlines()
    if len(lines) >= 500:
        raise ValidationFailedError(f"exported SKILL.md exceeds 500 lines ({len(lines)})")
    if _PERSONAL_PATH_RE.search(text):
        raise ValidationFailedError("exported SKILL.md contains a personal filesystem path")
    if not text.startswith("---\n"):
        raise ValidationFailedError("exported SKILL.md missing YAML frontmatter")
    end_idx = text.find("\n---\n", 4)
    if end_idx == -1:
        raise ValidationFailedError("exported SKILL.md frontmatter is unclosed")
    fm = text[4:end_idx]
    if f"name: {expected_name}" not in fm:
        raise ValidationFailedError("exported SKILL.md frontmatter name mismatch")
    if "USE FOR:" not in fm or "DO NOT USE FOR:" not in fm:
        raise ValidationFailedError("exported SKILL.md description missing USE FOR / DO NOT USE FOR")
    if fm.find("USE FOR:") > fm.find("DO NOT USE FOR:"):
        raise ValidationFailedError("exported SKILL.md description must put USE FOR before DO NOT USE FOR")

    h2_headings = [line.strip() for line in lines if line.startswith("## ")]
    if len(h2_headings) < 2 or h2_headings[-2:] != ["## Gotchas", "## Verify"]:
        raise ValidationFailedError("exported SKILL.md must end with ## Gotchas then ## Verify")


def _resolve_collision_safe_skill_name(repo_dir: Path, base_kebab: str, card_id: str) -> str:
    """Return a collision-safe skill directory name under `repo_dir/skills/`."""
    cand_path = repo_dir / "skills" / base_kebab / "SKILL.md"
    if not cand_path.is_file():
        return base_kebab
    try:
        existing = cand_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        existing = ""
    if f'card_id: "{card_id}"' in existing or card_id in existing:
        return base_kebab
    suffix = card_id[-6:]
    prefix = base_kebab[: max(1, 64 - len(suffix) - 1)].rstrip("-")
    return f"{prefix}-{suffix}"
