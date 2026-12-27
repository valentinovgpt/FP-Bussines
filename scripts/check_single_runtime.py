"""Detect duplicate FunPay polling runtimes without reading secrets.

The check only inspects process command lines. It never opens .env, Cardinal
configs, logs, or environment values, and it prints only process IDs and labels.
On unsupported hosts it exits successfully with a manual-check instruction.
"""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Iterable


def _label(command: str) -> str | None:
    normalized = command.lower().replace("\\", "/")
    if "funpaycardinal" in normalized or "funpay-cardinal" in normalized:
        return "cardinal"
    # Cardinal's documented Windows/Linux launcher is usually simply main.py.
    if normalized.endswith(" main.py") or normalized == "main.py":
        return "cardinal"
    if " -m app" in normalized or "/app/__main__.py" in normalized:
        return "commerce"
    return None


def find_conflicts(commands: Iterable[str]) -> list[str]:
    """Return human-readable runtime conflicts from sanitized command lines."""
    counts = {"cardinal": 0, "commerce": 0}
    for command in commands:
        label = _label(command)
        if label:
            counts[label] += 1

    conflicts: list[str] = []
    if counts["cardinal"] > 1:
        conflicts.append(f"found {counts['cardinal']} Cardinal processes; keep exactly one")
    if counts["cardinal"] and counts["commerce"]:
        conflicts.append("Cardinal and Commerce OS worker are both running; choose one runtime")
    return conflicts


def _process_commands() -> list[tuple[str, str]]:
    """Read PID and command text using the host's process tool, if available."""
    if os.name == "nt":
        command = [
            "powershell",
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            "Get-CimInstance Win32_Process | ForEach-Object { "
            "$($_.ProcessId) + [char]9 + $_.CommandLine }",
        ]
    else:
        command = ["ps", "-eo", "pid=,args="]
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode:
        return []
    rows: list[tuple[str, str]] = []
    for line in result.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        pid, _, command_line = line.partition("\t")
        if not command_line:
            # ps separates PID and args with spaces; retain only a numeric PID.
            pid, _, command_line = line.partition(" ")
            command_line = command_line.strip()
        if pid.isdigit() and command_line:
            rows.append((pid, command_line))
    return rows


def main() -> int:
    rows = _process_commands()
    if not rows:
        print("Process listing unavailable; manually confirm that only one runtime is started.")
        return 0

    conflicts = find_conflicts(command for _, command in rows)
    if conflicts:
        labels = [(pid, _label(command)) for pid, command in rows]
        for message in conflicts:
            print(f"ERROR: {message}")
        for pid, label in labels:
            if label:
                print(f"  pid={pid} runtime={label}")
        return 2

    print("OK: no Cardinal/Commerce OS duplicate runtime detected.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
