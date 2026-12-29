from pathlib import Path

from ops.readiness import check_readiness


def _set_worker_env(monkeypatch, data_dir: Path) -> None:
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test-token")
    monkeypatch.setenv("FUNPAY_GOLDEN_KEY", "test-key")
    monkeypatch.setenv("TELEGRAM_ADMIN_IDS", "123")
    monkeypatch.setenv("DATA_DIR", str(data_dir))
    monkeypatch.setenv("FUNPAY_POLL_SECONDS", "5")


def test_readiness_accepts_valid_local_configuration(tmp_path, monkeypatch):
    _set_worker_env(monkeypatch, tmp_path)

    assert check_readiness() == 0
    assert not (tmp_path / ".readiness-probe").exists()


def test_readiness_accepts_missing_worker_secrets_in_degraded_mode(tmp_path, monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("FUNPAY_GOLDEN_KEY", raising=False)
    monkeypatch.delenv("TELEGRAM_ADMIN_IDS", raising=False)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))

    # Readiness checks only API/filesystem prerequisites. The worker can be
    # offline while the SQLite HTTP API and static assets remain available.
    assert check_readiness() == 0


def test_readiness_rejects_invalid_non_secret_api_port(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("API_PORT", "not-a-port")

    assert check_readiness() == 1


def test_readiness_rejects_missing_data_dir(tmp_path, monkeypatch):
    missing = tmp_path / "does-not-exist"
    monkeypatch.setenv("DATA_DIR", str(missing))

    assert check_readiness() == 1