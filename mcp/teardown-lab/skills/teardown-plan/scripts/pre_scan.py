#!/usr/bin/env python3
"""Zero-token static pre-scanner for cloned repositories.

Standard library only (Python 3.10+). Never executes repo code or build scripts.
Thin CLI/re-export shim over core.scan_lib.
"""
from __future__ import annotations

import sys
from pathlib import Path


def _ensure_project_root() -> None:
    try:
        import core.scan_lib  # noqa: F401
        return
    except ImportError:
        pass
    here = Path(__file__).resolve()
    for base in here.parents:
        for cand in (base, base / "projects" / "teardown-lab"):
            if (cand / "core" / "scan_lib.py").is_file():
                if str(cand) not in sys.path:
                    sys.path.insert(0, str(cand))
                return


_ensure_project_root()

from core.scan_lib import *  # noqa: E402, F401, F403
from core.scan_lib import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
