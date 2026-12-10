"""Parity checking and syncing between canonical teardown-lab files and plugin/."""
from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from typing import Any, Dict, List, Tuple

PLUGIN_SYNC_PAIRS: List[Tuple[str, str]] = [
    ("hooks/guard_install.py", "plugin/hooks/guard_install.py"),
    ("hooks/hooks.json", "plugin/hooks/hooks.json"),
    ("skills/teardown-harvester/SKILL.md", "plugin/skills/teardown-harvester/SKILL.md"),
]


def _sha256_bytes(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_plugin_parity(td_root: Path) -> Dict[str, Any]:
    """Verify byte-for-byte parity between canonical sources and plugin/ copies."""
    pairs: List[Dict[str, Any]] = []
    drifted: List[str] = []

    for src_rel, dst_rel in PLUGIN_SYNC_PAIRS:
        src = td_root / src_rel
        dst = td_root / dst_rel
        if not src.is_file():
            status = "missing_source"
            src_sha = None
            dst_sha = _sha256_bytes(dst) if dst.is_file() else None
            drifted.append(dst_rel)
        elif not dst.is_file():
            status = "missing_dest"
            src_sha = _sha256_bytes(src)
            dst_sha = None
            drifted.append(dst_rel)
        else:
            src_sha = _sha256_bytes(src)
            dst_sha = _sha256_bytes(dst)
            if src_sha == dst_sha:
                status = "same"
            else:
                status = "differ"
                drifted.append(dst_rel)

        pairs.append({
            "src": src_rel,
            "dst": dst_rel,
            "status": status,
            "src_sha256": src_sha,
            "dst_sha256": dst_sha,
        })

    return {
        "ok": len(drifted) == 0,
        "plugin_exists": (td_root / "plugin").is_dir(),
        "pairs": pairs,
        "drifted": drifted,
    }


def sync_plugin_bundle(td_root: Path) -> Dict[str, Any]:
    """Copy canonical source files into plugin/ and return the sync summary."""
    copied: List[str] = []
    unchanged: List[str] = []
    missing: List[str] = []

    for src_rel, dst_rel in PLUGIN_SYNC_PAIRS:
        src = td_root / src_rel
        dst = td_root / dst_rel
        if not src.is_file():
            missing.append(src_rel)
            continue
        src_bytes = src.read_bytes()
        if dst.is_file() and dst.read_bytes() == src_bytes:
            unchanged.append(dst_rel)
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        copied.append(dst_rel)

    parity = check_plugin_parity(td_root)
    return {
        "ok": len(missing) == 0 and bool(parity.get("ok")),
        "copied": copied,
        "unchanged": unchanged,
        "missing": missing,
        "parity": parity,
    }
