"""Fast, network-free checks for a release candidate."""

from __future__ import annotations

import compileall
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
REQUIRED = (
    "Dockerfile",
    "docker-compose.yml",
    "requirements.txt",
    ".env.example",
    "app/__main__.py",
    "scripts/healthcheck.py",
    "index.html",
    "app.js",
    "styles.css",
)
SECRET_PATTERNS = (
    re.compile(r"(?i)(?:golden[_-]?key|bot[_-]?token|password|secret)\s*[:=]\s*['\"][^'\"]{12,}['\"]"),
    re.compile(r"(?i)gh[pousr]_[A-Za-z0-9_]{20,}"),
)


def main() -> int:
    failures: list[str] = []
    for relative in REQUIRED:
        if not (ROOT / relative).is_file():
            failures.append(f"missing required file: {relative}")
    if not compileall.compile_dir(str(ROOT / "app"), quiet=1, force=True):
        failures.append("Python compilation failed")
    for path in ROOT.rglob("*"):
        if (
            not path.is_file()
            or ".git" in path.parts
            or "funpay-cardinal" in path.parts
            or path.suffix in {".pyc", ".zip"}
        ):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for pattern in SECRET_PATTERNS:
            if pattern.search(text) and path.name not in {"release_check.py"}:
                failures.append(f"possible secret in {path.relative_to(ROOT)}")
                break
    if failures:
        print("Release checks failed:")
        print("\n".join(f"- {failure}" for failure in failures))
        return 1
    print("Release checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
