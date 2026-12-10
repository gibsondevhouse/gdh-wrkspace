#!/usr/bin/env python3
"""Manage forked/cloned repos across staging, active-teardown, and contributing.

Standard library only (Python 3.10+). Never runs repo hooks or submodules.
Thin CLI/re-export shim over core.clone_ops.
"""
from __future__ import annotations

import sys
from pathlib import Path


def _ensure_project_root() -> None:
    try:
        import core.clone_ops  # noqa: F401
        return
    except ImportError:
        pass
    here = Path(__file__).resolve()
    for base in here.parents:
        for cand in (base, base / "projects" / "teardown-lab"):
            if (cand / "core" / "clone_ops.py").is_file():
                if str(cand) not in sys.path:
                    sys.path.insert(0, str(cand))
                return


_ensure_project_root()

from core.clone_ops import *  # noqa: E402, F401, F403
from core.clone_ops import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
