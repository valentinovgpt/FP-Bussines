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

    @classmethod
    def from_environment(cls) -> "Settings":
        load_dotenv()
        raw_admin_ids = os.getenv("TELEGRAM_ADMIN_IDS", "")
        admin_ids = frozenset(
            int(value.strip())
            for value in raw_admin_ids.split(",")
            if value.strip()
        )
        return cls(
            telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
            funpay_golden_key=os.getenv("FUNPAY_GOLDEN_KEY", "").strip(),
            funpay_user_agent=os.getenv(
                "FUNPAY_USER_AGENT", "Mozilla/5.0"
            ).strip(),
            telegram_admin_ids=admin_ids,
            data_dir=Path(os.getenv("DATA_DIR", "data")),
            log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
            funpay_poll_seconds=int(os.getenv("FUNPAY_POLL_SECONDS", "5")),
        )

    def validate_for_run(self) -> None:
        missing = []
        if not self.telegram_bot_token:
            missing.append("TELEGRAM_BOT_TOKEN")
        if not self.funpay_golden_key:
            missing.append("FUNPAY_GOLDEN_KEY")
        if not self.telegram_admin_ids:
            missing.append("TELEGRAM_ADMIN_IDS")
        if missing:
            raise RuntimeError(
                "Заполни обязательные переменные окружения: "
                + ", ".join(missing)
            )

