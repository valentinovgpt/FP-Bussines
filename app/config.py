from dataclasses import dataclass
import importlib.util
import os
from pathlib import Path

try:  # python-dotenv is optional; the worker has a safe stdlib fallback.
    from dotenv import load_dotenv as _dotenv_load
except ImportError:  # pragma: no cover - exercised in minimal environments
    _dotenv_load = None


def _load_dotenv_fallback(path: Path | None = None) -> None:
    """Load simple KEY=VALUE lines without logging or requiring a package."""
    dotenv_path = path or Path.cwd() / ".env"
    if not dotenv_path.exists():
        return
    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("\"'")
        if key and key not in os.environ:
            os.environ[key] = value


def load_environment() -> None:
    if _dotenv_load is not None:
        _dotenv_load()
    else:
        _load_dotenv_fallback()


@dataclass(frozen=True)
class DependencyStatus:
    available: bool
    missing: tuple[str, ...]

    @property
    def reason(self) -> str:
        if self.available:
            return "worker dependencies available"
        return "missing Python packages: " + ", ".join(self.missing)


def detect_worker_dependencies() -> DependencyStatus:
    missing = tuple(
        package
        for package in ("aiogram", "FunPayAPI")
        if importlib.util.find_spec(package) is None
    )
    return DependencyStatus(not missing, missing)


@dataclass(frozen=True)
class Settings:
    telegram_bot_token: str
    funpay_golden_key: str
    funpay_user_agent: str
    telegram_admin_ids: frozenset[int]
    data_dir: Path
    log_level: str
    funpay_poll_seconds: int
    delivery_retries: int
    delivery_retry_base_seconds: float
    api_host: str
    api_port: int
    admin_api_token: str

    @classmethod
    def from_environment(cls) -> "Settings":
        load_environment()
        raw_admin_ids = os.getenv("TELEGRAM_ADMIN_IDS", "")
        try:
            admin_ids = frozenset(
                int(value.strip())
                for value in raw_admin_ids.split(",")
                if value.strip()
            )
        except ValueError:
            # Treat malformed worker-only configuration as unavailable so the
            # API can still start in degraded mode instead of crashing.
            admin_ids = frozenset()
        try:
            poll_seconds = int(os.getenv("FUNPAY_POLL_SECONDS", "5"))
            delivery_retries = int(os.getenv("DELIVERY_RETRIES", "3"))
            delivery_retry_base_seconds = float(
                os.getenv("DELIVERY_RETRY_BASE_SECONDS", "1")
            )
            api_port = int(os.getenv("API_PORT", "8080"))
        except ValueError as error:
            raise RuntimeError(
                "FUNPAY_POLL_SECONDS, DELIVERY_RETRIES и "
                "DELIVERY_RETRY_BASE_SECONDS должны быть числами"
            ) from error
        return cls(
            telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
            funpay_golden_key=os.getenv("FUNPAY_GOLDEN_KEY", "").strip(),
            funpay_user_agent=os.getenv(
                "FUNPAY_USER_AGENT", "Mozilla/5.0"
            ).strip(),
            telegram_admin_ids=admin_ids,
            data_dir=Path(os.getenv("DATA_DIR", "data")),
            log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
            funpay_poll_seconds=poll_seconds,
            delivery_retries=delivery_retries,
            delivery_retry_base_seconds=delivery_retry_base_seconds,
            api_host=os.getenv("API_HOST", "127.0.0.1").strip() or "127.0.0.1",
            api_port=api_port,
            admin_api_token=os.getenv("ADMIN_API_TOKEN", "").strip(),
        )

    def validate_for_run(self) -> None:
        missing = []
        if not self.telegram_bot_token:
            missing.append("TELEGRAM_BOT_TOKEN")
        if not self.funpay_golden_key:
            missing.append("FUNPAY_GOLDEN_KEY")
        if not self.telegram_admin_ids:
            missing.append("TELEGRAM_ADMIN_IDS")
        if self.funpay_poll_seconds < 1:
            missing.append("FUNPAY_POLL_SECONDS (должен быть >= 1)")
        if self.delivery_retries < 1:
            missing.append("DELIVERY_RETRIES (должен быть >= 1)")
        if self.delivery_retry_base_seconds <= 0:
            missing.append("DELIVERY_RETRY_BASE_SECONDS (должен быть > 0)")
        if not 1 <= self.api_port <= 65535:
            missing.append("API_PORT (должен быть от 1 до 65535)")
        if missing:
            raise RuntimeError(
                "Заполни обязательные переменные окружения: "
                + ", ".join(missing)
            )

    def validate_for_api(self) -> None:
        """Validate only values required to keep the API/static server alive."""
        errors = []
        if self.delivery_retries < 1:
            errors.append("DELIVERY_RETRIES (должен быть >= 1)")
        if self.delivery_retry_base_seconds <= 0:
            errors.append("DELIVERY_RETRY_BASE_SECONDS (должен быть > 0)")
        if not 1 <= self.api_port <= 65535:
            errors.append("API_PORT (должен быть от 1 до 65535)")
        if errors:
            raise RuntimeError("Некорректная конфигурация API: " + ", ".join(errors))

    def worker_config_errors(self) -> tuple[str, ...]:
        missing = []
        if not self.telegram_bot_token:
            missing.append("TELEGRAM_BOT_TOKEN")
        if not self.funpay_golden_key:
            missing.append("FUNPAY_GOLDEN_KEY")
        if not self.telegram_admin_ids:
            missing.append("TELEGRAM_ADMIN_IDS")
        if self.funpay_poll_seconds < 1:
            missing.append("FUNPAY_POLL_SECONDS")
        return tuple(missing)


def select_worker_mode(settings: Settings, dependencies: DependencyStatus) -> str:
    """Return ``full`` only when packages and non-secret config are ready."""
    return "full" if dependencies.available and not settings.worker_config_errors() else "degraded"

