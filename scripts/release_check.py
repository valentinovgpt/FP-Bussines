"""Fast, network-free checks for a release candidate.

Secret scanning is intentionally limited to tracked files when Git is
available. This avoids treating a CI-generated .env or local runtime state as
part of the release while still rejecting credentials committed to the tree.
"""

from __future__ import annotations

import compileall
from pathlib import Path
import re
import subprocess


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
TOKEN_PATTERNS = (
    re.compile(r"(?i)\b\d{8,12}:[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"(?i)\bgh[pousr]_[A-Za-z0-9_]{20,}\b"),
)
KNOWN_SECRET_ASSIGNMENT = re.compile(
    r"""(?im)^[ \t]*(?:TELEGRAM_BOT_TOKEN|FUNPAY_GOLDEN_KEY)[ \t]*=[ \t]*(?:"([^"\r\n]+)"|'([^'\r\n]+)'|([A-Za-z0-9][A-Za-z0-9._~+/=:-]{11,}))[ \t]*$"""
)
PLACEHOLDER_VALUES = {
    "ci-placeholder",
    "changeme",
    "replace-me",
    "your-token-here",
    "your_golden_key_here",
    "your-token",
}


def _tracked_paths(root: Path) -> list[Path] | None:
    try:
        result = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z"],
            capture_output=True,
            check=False,
        )
    except OSError:
        return None
    if result.returncode:
        return None
    names = result.stdout.decode("utf-8", errors="replace").split("\0")
    return [root / name for name in names if name]


def _candidate_paths(root: Path) -> list[Path]:
    tracked = _tracked_paths(root)
    if tracked is not None:
        return tracked
    # Unit tests and source archives may not have a .git directory. In that
    # fallback, ignore local environment files but scan all source artifacts.
    return [
        path
        for path in root.rglob("*")
        if path.is_file()
        and path.name not in {".env", ".env.local", ".env.production"}
    ]


def _is_placeholder(value: str) -> bool:
    normalized = value.strip().strip("\"'").lower()
    return (
        not normalized
        or normalized in PLACEHOLDER_VALUES
        or normalized.startswith("your_")
        or normalized.startswith("replace_")
        or normalized.startswith("<")
    )


def _contains_secret(text: str) -> bool:
    if any(pattern.search(text) for pattern in TOKEN_PATTERNS):
        return True
    for match in KNOWN_SECRET_ASSIGNMENT.finditer(text):
        value = next((part for part in match.groups() if part is not None), "")
        if len(value.strip()) >= 12 and not _is_placeholder(value):
            return True
    return False


def find_secret_failures(root: Path = ROOT) -> list[str]:
    """Return repository-relative tracked files that appear to contain secrets."""
    failures: list[str] = []
    for path in _candidate_paths(root):
        if (
            not path.is_file()
            or ".git" in path.parts
            or path.suffix in {".pyc", ".zip"}
            or path.name == "release_check.py"
        ):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        if _contains_secret(text):
            failures.append(str(path.relative_to(root)))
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
