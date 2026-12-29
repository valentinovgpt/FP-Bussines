from pathlib import Path


def test_process_order_uses_explicit_admin_ids() -> None:
    source = Path(__file__).parents[1].joinpath("app", "__main__.py").read_text(
        encoding="utf-8"
    )
    assert "for admin_id in admin_ids:" in source
    assert "bot._admin_ids" not in source
