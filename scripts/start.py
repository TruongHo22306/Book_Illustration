from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def npm_command() -> str:
    return "npm.cmd" if os.name == "nt" else "npm"


def start_process(command: list[str], cwd: Path) -> subprocess.Popen[bytes]:
    kwargs: dict[str, object] = {"cwd": cwd}
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    return subprocess.Popen(command, **kwargs)


def stop_processes(processes: list[subprocess.Popen[bytes]]) -> None:
    for process in processes:
        if process.poll() is None:
            if os.name == "nt":
                subprocess.run(
                    ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            else:
                os.killpg(process.pid, signal.SIGTERM)

    for process in processes:
        if process.poll() is None:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()


def main() -> int:
    def request_stop(_signum: int, _frame: object) -> None:
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, request_stop)
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, request_stop)

    commands = [
        (
            "backend",
            [sys.executable, "-m", "uvicorn", "app.main:app", "--reload"],
            ROOT / "backend",
        ),
        (
            "frontend",
            [npm_command(), "run", "dev"],
            ROOT / "frontend",
        ),
    ]

    processes: list[subprocess.Popen[bytes]] = []

    try:
        for name, command, cwd in commands:
            print(f"Starting {name}...", flush=True)
            processes.append(start_process(command, cwd))

        while True:
            for (name, _, _), process in zip(commands, processes):
                returncode = process.poll()
                if returncode is not None:
                    print(
                        f"{name} exited with code {returncode}; stopping remaining processes.",
                        flush=True,
                    )
                    stop_processes(processes)
                    return returncode
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("Stopping development processes...", flush=True)
        stop_processes(processes)
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
