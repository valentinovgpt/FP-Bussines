from dataclasses import dataclass
import os
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    telegram_bot_token: str
    funpay_golden_key: str
    funpay_user_agent: str
    telegram_admin_ids: frozenset[int]
    data_dir: Path
    log_level: str
    funpay_poll_seconds: int
    order_processing_lease_seconds: int
    web_host: str
    web_port: int

    @classmethod
    def from_environment(cls) -> "Settings":
        load_dotenv(override=False)
        raw_admin_ids = os.getenv("TELEGRAM_ADMIN_IDS", "")
        admin_ids: set[int] = set()
        invalid_admin_ids: list[str] = []
        for value in raw_admin_ids.split(","):
            value = value.strip()
            if not value:
                continue
            try:
                admin_ids.add(int(value))
            except ValueError:
                invalid_admin_ids.append(value)
        if invalid_admin_ids:
            raise ValueError(
                "TELEGRAM_ADMIN_IDS должен содержать целые числа: "
                + ", ".join(invalid_admin_ids)
            )
        return cls(
            telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
            funpay_golden_key=os.getenv("FUNPAY_GOLDEN_KEY", "").strip(),
            funpay_user_agent=os.getenv(
                "FUNPAY_USER_AGENT", "Mozilla/5.0"
            ).strip(),
            telegram_admin_ids=frozenset(admin_ids),
            data_dir=Path(os.getenv("DATA_DIR", "data")).expanduser(),
            log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
            funpay_poll_seconds=_positive_int_from_env("FUNPAY_POLL_SECONDS", 5),
            order_processing_lease_seconds=_positive_int_from_env(
                "ORDER_PROCESSING_LEASE_SECONDS", 300
            ),
            web_host=os.getenv("WEB_HOST", "127.0.0.1").strip(),
            web_port=_nonnegative_int_from_env("WEB_PORT", 8080),
        )

    def validate_for_run(self) -> None:
        missing = []
        if not self.telegram_bot_token:
            missing.append("TELEGRAM_BOT_TOKEN")
        if not self.funpay_golden_key:
            missing.append("FUNPAY_GOLDEN_KEY")
        if not self.telegram_admin_ids:
            missing.append("TELEGRAM_ADMIN_IDS")
        if self.log_level not in {"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"}:
            raise RuntimeError("LOG_LEVEL должен быть CRITICAL, ERROR, WARNING, INFO или DEBUG")
        if not self.web_host:
            raise RuntimeError("WEB_HOST не может быть пустым")
        if missing:
            raise RuntimeError(
                "Заполни обязательные переменные окружения: "
                + ", ".join(missing)
            )


def _positive_int_from_env(name: str, default: int) -> int:
    raw = os.getenv(name, str(default)).strip()
    try:
        value = int(raw)
    except ValueError as error:
        raise ValueError(f"{name} должен быть целым числом") from error
    if value <= 0:
        raise ValueError(f"{name} должен быть положительным")
    return value


def _nonnegative_int_from_env(name: str, default: int) -> int:
    raw = os.getenv(name, str(default)).strip()
    try:
        value = int(raw)
    except ValueError as error:
        raise ValueError(f"{name} должен быть целым числом") from error
    if value < 0 or value > 65535:
        raise ValueError(f"{name} должен быть от 0 до 65535")
    return value

