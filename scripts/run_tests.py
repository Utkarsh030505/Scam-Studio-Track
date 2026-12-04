"""Run test suite with pytest if installed, otherwise unittest discovery."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    if importlib.util.find_spec("pytest") is not None:
        cmd = [sys.executable, "-m", "pytest", "-m", "not live", "tests"]
        return subprocess.call(cmd, cwd=REPO_ROOT)

    loader = unittest.TestLoader()
    suite = loader.discover(
        str(REPO_ROOT / "tests"), pattern="test_*.py", top_level_dir=str(REPO_ROOT)
    )
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
