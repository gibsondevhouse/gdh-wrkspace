#!/usr/bin/env python3
"""Validate teardown-lab agent definitions (*.md) for structure and least-privilege tools.

Standard library only (Python 3.10+).
Thin CLI/re-export shim over core.agent_validation.
"""
from __future__ import annotations

import sys
from pathlib import Path


def _ensure_project_root() -> None:
    try:
        import core.agent_validation  # noqa: F401
        return
    except ImportError:
        pass
    here = Path(__file__).resolve()
    for base in here.parents:
        for cand in (base, base / "projects" / "teardown-lab"):
            if (cand / "core" / "agent_validation.py").is_file():
                if str(cand) not in sys.path:
                    sys.path.insert(0, str(cand))
                return


_ensure_project_root()

from core.agent_validation import *  # noqa: E402, F401, F403
from core.agent_validation import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
