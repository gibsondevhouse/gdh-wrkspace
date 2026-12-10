#!/usr/bin/env python3
"""Cross-platform MCP launcher for the distributable teardown-lab plugin.

Ensures TEARDOWN_LAB_HOME defaults to ~/.teardown-lab when running outside a
writable teardown-lab checkout so the plugin cache never stores user data.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path


def _find_writable_checkout() -> Path | None:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (
            (parent / "core" / "mcp_server.py").is_file()
            and parent.parent.name == "projects"
            and (parent.parent.parent / "clones").is_dir()
            and os.access(parent, os.W_OK)
        ):
            return parent
    return None


def _venv_python(checkout: Path) -> Path:
    if os.name == "nt":
        return checkout / ".venv" / "Scripts" / "python.exe"
    return checkout / ".venv" / "bin" / "python"


def _resolve_teardown_lab_home(checkout: Path | None) -> str:
    env_home = os.environ.get("TEARDOWN_LAB_HOME")
    if env_home:
        return env_home
    if checkout is not None:
        return str(checkout)
    return str((Path.home() / ".teardown-lab").resolve())


def main() -> int:
    checkout = _find_writable_checkout()
    os.environ["TEARDOWN_LAB_HOME"] = _resolve_teardown_lab_home(checkout)

    if checkout is not None:
        venv_py = _venv_python(checkout)
        if venv_py.is_file() and Path(sys.executable).resolve() != venv_py.resolve():
            if os.name == "nt":
                return subprocess.call([str(venv_py), "-m", "core.mcp_server", *sys.argv[1:]], cwd=str(checkout))
            os.chdir(str(checkout))
            os.execv(str(venv_py), [str(venv_py), "-m", "core.mcp_server", *sys.argv[1:]])
        if str(checkout) not in sys.path:
            sys.path.insert(0, str(checkout))

    try:
        import mcp  # type: ignore  # noqa: F401
        from core.mcp_server import main as mcp_main

        return mcp_main(sys.argv[1:])
    except ImportError:
        pass

    lab_mcp = shutil.which("lab-mcp")
    if lab_mcp:
        if os.name == "nt":
            return subprocess.call([lab_mcp, *sys.argv[1:]])
        os.execv(lab_mcp, [lab_mcp, *sys.argv[1:]])

    sys.stderr.write(
        "error: teardown-lab MCP server dependencies (`teardown-lab`, `mcp`) are not available in this Python environment.\n"
        "Install with: uv tool install teardown-lab  (or `pip install teardown-lab`, or run `uv sync` in a teardown-lab checkout).\n"
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
