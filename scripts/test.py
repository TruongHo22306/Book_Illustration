from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def npm_command() -> str:
    return "npm.cmd" if os.name == "nt" else "npm"


def run_suite(name: str, command: list[str], cwd: Path) -> int:
    print(f"\n== Running {name} tests ==", flush=True)
    completed = subprocess.run(command, cwd=cwd)
    if completed.returncode != 0:
        print(f"\n{name} tests failed with exit code {completed.returncode}.", flush=True)
    return completed.returncode


def main() -> int:
    backend_result = run_suite(
        "backend",
        [sys.executable, "-m", "pytest", "tests", "-p", "no:cacheprovider"],
        ROOT / "backend",
    )
    if backend_result != 0:
        return backend_result

    frontend_result = run_suite(
        "frontend",
        [npm_command(), "test"],
        ROOT / "frontend",
    )
    return frontend_result


if __name__ == "__main__":
    raise SystemExit(main())
