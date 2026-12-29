from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
INDEX = (ROOT / "index.html").read_text(encoding="utf-8")
APP = (ROOT / "app.js").read_text(encoding="utf-8")


def test_storefront_never_fakes_payment_or_delivery() -> None:
    assert "Оплачен" not in APP
    assert "Автовыдача запущена" not in APP
    assert "buy.disabled = true" in APP
    assert "aria-disabled" in APP


def test_storefront_points_to_funpay_and_telegram_flow() -> None:
    assert "Заказ оформляется на FunPay" in INDEX
    assert "Telegram-бот" in INDEX
    assert "https://t.me/FUNPAYstarscard_bot" in INDEX
    assert "не принимает оплату" in INDEX
    assert "Заказ через FunPay" in APP
    assert "Статусы заказов доступны через защищённый API владельца." in APP
    assert "после входа" not in APP


def test_storefront_has_accessible_catalog_controls() -> None:
    assert 'class="brand-mark" aria-hidden="true"' in INDEX
    assert 'id="catalog" class="products" role="list"' in INDEX
    assert 'aria-pressed="true"' in INDEX
    assert "item.setAttribute('aria-pressed', String(active))" in APP
    assert "art.setAttribute('aria-hidden', 'true')" in APP
