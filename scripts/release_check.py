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
    "app/instance_lock.py",
    "funpay-cardinal/plugins/funpay_commerce_os.py",
    "scripts/check_single_runtime.py",
    "scripts/healthcheck.py",
    "index.html",
    "app.js",
    "styles.css",
)
SECRET_PATTERNS = (
    re.compile(
        r"(?i)(?:golden[_-]?key|bot[_-]?token|password|secret)"
        r"\s*[:=]\s*['\"][^'\"]{12,}['\"]"
    ),
    re.compile(
        r"(?im)^\s*(?:TELEGRAM_BOT_TOKEN|FUNPAY_GOLDEN_KEY)"
        r"\s*=\s*(?!\s*$)(?!\s*(?:#|your_|replace|changeme|ci-placeholder))"
        r"[^\s#]{12,}\s*$"
    ),
    re.compile(r"(?i)\b\d{8,12}:[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"(?i)gh[pousr]_[A-Za-z0-9_]{20,}"),
)


def find_secret_failures(root: Path = ROOT) -> list[str]:
    """Return repository-relative files that appear to contain credentials."""
    failures: list[str] = []
    for path in root.rglob("*"):
        if (
            not path.is_file()
            or ".git" in path.parts
            or path.suffix in {".pyc", ".zip"}
        ):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for pattern in SECRET_PATTERNS:
            if pattern.search(text) and path.name not in {"release_check.py"}:
                failures.append(str(path.relative_to(root)))
                break
    return sorted(set(failures))


def main() -> int:
    failures: list[str] = []
    for relative in REQUIRED:
        if not (ROOT / relative).is_file():
            failures.append(f"missing required file: {relative}")
    if not compileall.compile_dir(str(ROOT / "app"), quiet=1, force=True):
        failures.append("Python compilation failed")
    for relative in find_secret_failures():
        failures.append(f"possible secret in {relative}")
    if failures:
        print("Release checks failed:")
        print("\n".join(f"- {failure}" for failure in failures))
        return 1
    print("Release checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
