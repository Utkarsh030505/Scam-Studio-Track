"""Cross-platform `make check` runner: schemas, lint/syntax, tests, and fixtures."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def _run(cmd: list[str], label: str) -> int:
    print(f"==> {label}")
    rc = subprocess.call(cmd, cwd=REPO_ROOT)
    if rc != 0:
        print(f"FAILED: {label}", file=sys.stderr)
    return rc


def main() -> int:
    if (
        rc := _run([sys.executable, "-m", "contracts.export_schemas"], "Export JSON schemas")
    ) != 0:
        return rc

    if importlib.util.find_spec("ruff") is not None:
        if (
            rc := _run(
                [
                    sys.executable,
                    "-m",
                    "ruff",
                    "check",
                    "enfoldai",
                    "contracts",
                    "tests",
                    "scripts",
                ],
                "Ruff lint",
            )
        ) != 0:
            return rc
    else:
        if (
            rc := _run(
                [
                    sys.executable,
                    "-m",
                    "compileall",
                    "-q",
                    "enfoldai",
                    "contracts",
                    "tests",
                    "scripts",
                ],
                "Bytecode syntax check (ruff not installed)",
            )
        ) != 0:
            return rc

    if (rc := _run([sys.executable, "scripts/run_tests.py"], "Unit tests (offline)")) != 0:
        return rc

    if (
        rc := _run(
            [sys.executable, "scripts/validate_fixtures.py"],
            "Data & fixture guardrail validation",
        )
    ) != 0:
        return rc

    print("ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
